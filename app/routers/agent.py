from fastapi import APIRouter
from ..llm.phi_client import ask_phi
from ..llm.prompts import ROUTING_PROMPT, CHAT_PROMPT
from ..tools.executor import extract_json, call_tool
from ..formatters.base import format_tool_response

router = APIRouter()

@router.post("/agent")
def ai_agent(body: dict):
    user_message = body.get("message", "").strip()
    if not user_message:
        return {"type": "text", "data": "Please type something!"}

    # Let the LLM decide everything — no keyword guessing
    routing_prompt = ROUTING_PROMPT.format(user_message=user_message.lower())
    ai_reply = ask_phi(routing_prompt, num_predict=80)
    print("AI RAW RESPONSE:", ai_reply)

    action = extract_json(ai_reply)
    print("EXTRACTED ACTION:", action)

    if not action:
        # Fallback to chat if routing fails
        chat_prompt = CHAT_PROMPT.format(user_message=user_message)
        reply = ask_phi(chat_prompt, num_predict=100)
        return {"type": "text", "data": reply.strip()}

    tool_name = action.get("tool", "GENERAL_CONVERSATION")
    params = action.get("params", {})

    # Validate SEARCH_PRODUCTS has a usable searchTerm
    if tool_name == "SEARCH_PRODUCTS":
        search_term = params.get("searchTerm", "").strip()
        if not search_term or len(search_term) < 2:
            tool_name = "GENERAL_CONVERSATION"

    if tool_name == "GENERAL_CONVERSATION":
        chat_prompt = CHAT_PROMPT.format(user_message=user_message)
        reply = ask_phi(chat_prompt, num_predict=100)
        return {"type": "text", "data": reply.strip()}

    api_response = call_tool(tool_name, params)
    print("API RESPONSE:", str(api_response)[:300])

    if not api_response or "error" in api_response:
        return {"type": "text", "data": "Sorry, I couldn't fetch that right now. Please try again."}

    formatted_text = format_tool_response(tool_name, api_response)
    return {"type": "api", "tool": tool_name, "text": formatted_text, "data": api_response}