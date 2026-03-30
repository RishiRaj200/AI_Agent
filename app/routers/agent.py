from fastapi import APIRouter
from ..llm.phi_client import ask_phi
from ..llm.prompts import build_routing_prompt, build_chat_prompt
from ..tools.executor import extract_json, call_tool
from ..formatters.base import format_tool_response

router = APIRouter()

# In-memory product cache.
product_cache: dict = {}
title_index: dict = {}

# In-memory cart item cache: { lineItemId(str) -> { quantity, title, ... } }
cart_item_cache: dict = {}

# Last viewed product ID (used for "add this to cart" style commands)
last_viewed_product_id: str = "none"


def update_product_cache(products: list):
    for p in products:
        pid = str(p.get("productId") or p.get("id") or "").strip()
        if not pid:
            continue

        title = (p.get("title") or p.get("title_ar") or "").strip()
        title_key = title.lower()

        variant_id = (
            p.get("variantId")
            or p.get("skuId")
            or (p.get("variants") or [{}])[0].get("variantId")
            or (p.get("variants") or [{}])[0].get("id")
            or pid
        )

        entry = {
            "id": pid,
            "title": title,
            "image": p.get("image"),
            "price": p.get("price", {}).get("amount"),
            "currency": p.get("price", {}).get("currency", "USD"),
            "rating": p.get("rating"),
            "variantId": str(variant_id),
        }

        product_cache[pid] = entry

        if title_key:
            if title_key not in title_index:
                title_index[title_key] = []
            if pid not in title_index[title_key]:
                title_index[title_key].append(pid)

    print(f"Cache size: {len(product_cache)} products, {len(title_index)} title keys")


def update_cart_item_cache(items: list):
    """Cache cart line items by lineItemId for quantity lookups."""
    cart_item_cache.clear()
    for item in items:
        lid = str(item.get("lineItemId") or item.get("id") or item.get("uniqueId") or "").strip()
        if not lid:
            continue
        cart_item_cache[lid] = {
            "lineItemId": lid,
            "title": item.get("name") or item.get("title") or "Unknown",
            "quantity": int(item.get("quantity", 1)),
            "productId": str(item.get("productId") or ""),
        }
    print(f"Cart item cache: {len(cart_item_cache)} items → {list(cart_item_cache.keys())}")


def resolve_product_id(params: dict) -> str | None:
    # If name is numeric, treat it as a productId
    name = params.get("name", "").strip()
    if name and name.isdigit():
        params["productId"] = name
        params["name"] = ""

    pid = str(params.get("productId", "")).strip()
    if pid and pid in product_cache:
        return pid

    name = params.get("name", "").lower().strip()
    if not name:
        return None

    if name in title_index and title_index[name]:
        return title_index[name][0]

    for key, ids in title_index.items():
        if name in key or key in name:
            return ids[0]

    return None


@router.post("/agent")
def ai_agent(body: dict):
    global last_viewed_product_id

    user_message = body.get("message", "").strip()
    if not user_message:
        return {"type": "text", "data": "Please type something!"}

    cart_id = body.get("cartId", "").strip()
    customer_id = body.get("customerId", "").strip()
    print(f"Cart context → cartId: {cart_id}, customerId: {customer_id}")

    # ── Build and send routing prompt ────────────────────────────────────────
    routing_prompt = build_routing_prompt(
        user_message=user_message.lower(),
        last_viewed_product_id=last_viewed_product_id,
    )
    ai_reply = ask_phi(routing_prompt, num_predict=80)
    print("AI RAW RESPONSE:", ai_reply)

    action = extract_json(ai_reply)
    print("EXTRACTED ACTION:", action)

    if not action:
        chat_prompt = build_chat_prompt(user_message)
        reply = ask_phi(chat_prompt, num_predict=100)
        return {"type": "text", "data": reply.strip()}

    tool_name = action.get("tool", "GENERAL_CONVERSATION")
    params = action.get("params", {})

    # ── Validate SEARCH_PRODUCTS ─────────────────────────────────────────────
    if tool_name == "SEARCH_PRODUCTS":
        search_term = params.get("searchTerm", "").strip()
        if not search_term or len(search_term) < 2:
            tool_name = "GENERAL_CONVERSATION"

    # ── Resolve PRODUCT_DETAILS ──────────────────────────────────────────────
    if tool_name == "PRODUCT_DETAILS":
        resolved_id = resolve_product_id(params)
        if not resolved_id:
            return {
                "type": "text",
                "data": "I couldn't find that product in the current results. Try searching for it first!",
            }
        params["productId"] = resolved_id

    # ── VIEW_CART ────────────────────────────────────────────────────────────
    if tool_name == "VIEW_CART":
        if not cart_id:
            return {
                "type": "text",
                "data": "I couldn't find your cart. Please make sure you're logged in.",
            }
        params["cartId"] = cart_id

    # ── ADD_TO_CART ──────────────────────────────────────────────────────────
    if tool_name == "ADD_TO_CART":
        if not cart_id or not customer_id:
            return {
                "type": "text",
                "data": "I couldn't add to cart. Please make sure you're logged in.",
            }

        name = params.get("name", "").strip()
        pid = str(params.get("productId", "")).strip()
        if not name and not pid:
            if last_viewed_product_id and last_viewed_product_id != "none":
                params["productId"] = last_viewed_product_id

        resolved_id = resolve_product_id(params)
        if not resolved_id:
            # Final fallback to last viewed product
            if last_viewed_product_id and last_viewed_product_id != "none":
                resolved_id = last_viewed_product_id
            else:
                return {
                    "type": "text",
                    "data": "I couldn't find that product. Try searching for it first, then ask me to add it!",
                }

        params["productId"] = resolved_id
        params["cartId"] = cart_id
        params["customerId"] = customer_id
        params.setdefault("quantity", 1)

        cached = product_cache.get(resolved_id, {})
        cached_variant = cached.get("variantId")
        variant_id = params.get("variantId") or cached_variant or resolved_id
        params["variantId"] = int(variant_id) if str(variant_id).isdigit() else variant_id

    # ── UPDATE_CART_ITEM ─────────────────────────────────────────────────────
    if tool_name == "UPDATE_CART_ITEM":
        if not cart_id:
            return {
                "type": "text",
                "data": "I couldn't update your cart. Please make sure you're logged in.",
            }

        line_item_id = str(params.get("lineItemId", "")).strip()
        if not line_item_id:
            return {
                "type": "text",
                "data": "I couldn't identify which cart item to update. Please specify the item ID.",
            }

        operation = params.get("operation", "set").lower()  # increase / decrease / remove / set
        quantity_delta = abs(int(params.get("quantityDelta", 0)))

        # Resolve the new quantity
        if operation == "remove":
            new_quantity = 0
        elif operation == "set":
            new_quantity = quantity_delta  # delta IS the target quantity for "set"
        else:
            # increase or decrease — need the current quantity
            cached_item = cart_item_cache.get(line_item_id)

            if cached_item:
                current_qty = cached_item["quantity"]
            else:
                # Cache miss: fetch the cart live to get current quantity
                print(f"Cache miss for lineItemId {line_item_id}, fetching cart live...")
                live_cart = call_tool("VIEW_CART", {"cartId": cart_id})
                if live_cart:
                    live_items = (
                        live_cart.get("viewCartAction", {})
                        .get("message", {})
                        .get("data", {})
                        .get("lineItems", [])
                    )
                    update_cart_item_cache(live_items)
                    cached_item = cart_item_cache.get(line_item_id)

                current_qty = cached_item["quantity"] if cached_item else 1

            if operation == "increase":
                new_quantity = current_qty + quantity_delta
            elif operation == "decrease":
                new_quantity = max(0, current_qty - quantity_delta)
            else:
                new_quantity = quantity_delta  # fallback

        params["cartId"] = cart_id
        params["lineItemId"] = line_item_id
        params["quantity"] = new_quantity
        print(f"UPDATE_CART_ITEM → lineItemId: {line_item_id}, operation: {operation}, new_quantity: {new_quantity}")

    # ── General conversation ─────────────────────────────────────────────────
    if tool_name == "GENERAL_CONVERSATION":
        chat_prompt = build_chat_prompt(user_message)
        reply = ask_phi(chat_prompt, num_predict=100)
        return {"type": "text", "data": reply.strip()}

    api_response = call_tool(tool_name, params)
    print("API RESPONSE:", str(api_response)[:300])

    if not api_response or "error" in api_response:
        return {
            "type": "text",
            "data": "Sorry, I couldn't fetch that right now. Please try again.",
        }

    # ── Cache products after SEARCH_PRODUCTS ─────────────────────────────────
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
                api_response["plp"]["message"]["data"]["productsList"] = filtered

                if not filtered:
                    return {"type": "text", "data": "No products found in that price range."}

    # ── Cache products after GET_TRENDING ────────────────────────────────────
    if tool_name == "GET_TRENDING":
        for section in api_response.get("homeRecommendation", {}).values():
            products = (
                section.get("message", {})
                .get("data", {})
                .get("productsList", [])
            )
            if products:
                update_product_cache(products)

    # ── Cache cart items after VIEW_CART ─────────────────────────────────────
    if tool_name == "VIEW_CART":
        items = (
            api_response.get("viewCartAction", {})
            .get("message", {})
            .get("data", {})
            .get("lineItems", [])
        )
        if items:
            update_cart_item_cache(items)

    # ── Update last viewed product after PRODUCT_DETAILS ────────────────────
    if tool_name == "PRODUCT_DETAILS":
        viewed_id = (
            api_response.get("productDetails", {})
            .get("message", {})
            .get("data", {})
            .get("productDetails", {})
            .get("prodid", "none")
        )
        if viewed_id and viewed_id != "none":
            last_viewed_product_id = viewed_id
            print(f"Last viewed product updated → {last_viewed_product_id}")

    formatted_text = format_tool_response(tool_name, api_response)
    return {
        "type": "api",
        "tool": tool_name,
        "text": formatted_text,
        "data": api_response,
    }