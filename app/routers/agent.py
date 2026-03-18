from fastapi import APIRouter
from ..llm.phi_client import ask_phi
from ..llm.prompts import ROUTING_PROMPT, CHAT_PROMPT
from ..tools.executor import extract_json, call_tool
from ..formatters.base import format_tool_response

router = APIRouter()

@router.post("/agent")
def ai_agent(body: dict):
    user_message = body.get("message", "").strip().lower()

    if user_message in ["hi", "hello", "hey"]:
        tool_name = "GENERAL_CONVERSATION"
        params = {}
    else:
        routing_prompt = ROUTING_PROMPT.format(user_message=user_message)
        ai_reply = ask_phi(routing_prompt, num_predict=60)
        print("AI RAW RESPONSE:", ai_reply)

        action = extract_json(ai_reply)
        if not action:
            return {"type": "text", "data": "Sorry, I couldn't understand that. Try asking about trending products!"}

        print("EXTRACTED ACTION:", action)
        tool_name = action.get("tool")
        params = action.get("params", {})

    if tool_name == "GENERAL_CONVERSATION":
        chat_prompt = CHAT_PROMPT.format(user_message=user_message)
        reply = ask_phi(chat_prompt, num_predict=80)
        return {"type": "text", "data": reply.strip()}

    api_response = call_tool(tool_name, params)
    if not api_response or "error" in api_response:
        return {"type": "text", "data": "Sorry, I couldn't fetch that right now. Please try again."}

    formatted_text = format_tool_response(tool_name, api_response)
    return {"type": "api", "tool": tool_name, "text": formatted_text, "data": api_response}