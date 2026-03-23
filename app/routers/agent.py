from fastapi import APIRouter
from ..llm.phi_client import ask_phi
from ..llm.prompts import ROUTING_PROMPT, CHAT_PROMPT
from ..tools.executor import extract_json, call_tool
from ..formatters.base import format_tool_response

router = APIRouter()

# In-memory product cache.
# PRIMARY store: { productId(str) -> product_entry }
# TITLE index:   { lowercased_title -> [productId, productId, ...] }
# This avoids duplicate titles overwriting each other.
product_cache: dict = {}          # id -> entry
title_index: dict = {}            # lowercased title -> list of ids


def update_product_cache(products: list):
    """Cache products from a productsList by id, and index by title."""
    for p in products:
        pid = str(p.get("productId") or p.get("id") or "").strip()
        if not pid:
            continue

        title = (p.get("title") or p.get("title_ar") or "").strip()
        title_key = title.lower()

        entry = {
            "id": pid,
            "title": title,
            "image": p.get("image"),
            "price": p.get("price", {}).get("amount"),
            "currency": p.get("price", {}).get("currency", "USD"),
            "rating": p.get("rating"),
        }

        product_cache[pid] = entry

        # Build title index: one title can map to many ids
        if title_key:
            if title_key not in title_index:
                title_index[title_key] = []
            if pid not in title_index[title_key]:
                title_index[title_key].append(pid)

    print(f"Cache size: {len(product_cache)} products, {len(title_index)} title keys")
    print("Cached IDs:", list(product_cache.keys()))


def resolve_product_id(params: dict) -> str | None:
    """
    Resolve a productId from params.
    Priority:
      1. Direct productId in params (already a known id)
      2. Exact title match in title_index → return first id
      3. Partial title match in title_index
      4. Partial match scanning all cached titles
    """
    # 1. Direct ID
    pid = str(params.get("productId", "")).strip()
    if pid and pid in product_cache:
        print(f"Resolved by direct id: {pid}")
        return pid

    name = params.get("name", "").lower().strip()
    if not name:
        return None

    # 2. Exact title match
    if name in title_index and title_index[name]:
        resolved = title_index[name][0]
        print(f"Resolved '{name}' by exact title match -> id {resolved}")
        return resolved

    # 3. Partial match in title_index keys
    for key, ids in title_index.items():
        if name in key or key in name:
            resolved = ids[0]
            print(f"Resolved '{name}' by partial title match '{key}' -> id {resolved}")
            return resolved

    print(f"Could not resolve '{name}'. Cache title keys: {list(title_index.keys())[:10]}")
    return None


@router.post("/agent")
def ai_agent(body: dict):
    user_message = body.get("message", "").strip()
    if not user_message:
        return {"type": "text", "data": "Please type something!"}

    routing_prompt = ROUTING_PROMPT.format(user_message=user_message.lower())
    ai_reply = ask_phi(routing_prompt, num_predict=80)
    print("AI RAW RESPONSE:", ai_reply)

    action = extract_json(ai_reply)
    print("EXTRACTED ACTION:", action)

    if not action:
        chat_prompt = CHAT_PROMPT.format(user_message=user_message)
        reply = ask_phi(chat_prompt, num_predict=100)
        return {"type": "text", "data": reply.strip()}

    tool_name = action.get("tool", "GENERAL_CONVERSATION")
    params = action.get("params", {})

    # Validate SEARCH_PRODUCTS
    if tool_name == "SEARCH_PRODUCTS":
        search_term = params.get("searchTerm", "").strip()
        if not search_term or len(search_term) < 2:
            tool_name = "GENERAL_CONVERSATION"

    # Resolve PRODUCT_DETAILS: name -> confirmed productId
    if tool_name == "PRODUCT_DETAILS":
        resolved_id = resolve_product_id(params)
        if not resolved_id:
            return {
                "type": "text",
                "data": (
                    "I couldn't find that product in the current results. "
                    "Try searching for it first!"
                ),
            }
        params["productId"] = resolved_id
        print(f"PRODUCT_DETAILS will call PDP with productId: {resolved_id}")

    if tool_name == "GENERAL_CONVERSATION":
        chat_prompt = CHAT_PROMPT.format(user_message=user_message)
        reply = ask_phi(chat_prompt, num_predict=100)
        return {"type": "text", "data": reply.strip()}

    api_response = call_tool(tool_name, params)
    print("API RESPONSE:", str(api_response)[:300])

    if not api_response or "error" in api_response:
        return {
            "type": "text",
            "data": "Sorry, I couldn't fetch that right now. Please try again.",
        }

    # Populate cache after PLP
    if tool_name == "SEARCH_PRODUCTS":
        products = (
            api_response.get("plp", {})
            .get("message", {})
            .get("data", {})
            .get("productsList", [])
        )
        if products:
            product_cache.clear()
            title_index.clear()
            update_product_cache(products)

            # ── Price filtering ──────────────────────────────
            min_price = params.get("minPrice")
            max_price = params.get("maxPrice")

            if min_price is not None or max_price is not None:
                def in_range(p):
                    try:
                        price = float(p.get("price", {}).get("amount", 0))
                        if min_price is not None and price < float(min_price):
                            return False
                        if max_price is not None and price > float(max_price):
                            return False
                        return True
                    except (TypeError, ValueError):
                        return False

                filtered = list(filter(in_range, products))

                # Overwrite productsList in response with filtered results
                api_response["plp"]["message"]["data"]["productsList"] = filtered

                if not filtered:
                    return {
                        "type": "text",
                        "data": f"No products found in that price range."
                    }

    # Populate cache after trending
    if tool_name == "GET_TRENDING":
        for section in api_response.get("homeRecommendation", {}).values():
            products = (
                section.get("message", {})
                .get("data", {})
                .get("productsList", [])
            )
            if products:
                update_product_cache(products)

    formatted_text = format_tool_response(tool_name, api_response)
    return {
        "type": "api",
        "tool": tool_name,
        "text": formatted_text,
        "data": api_response,
    }