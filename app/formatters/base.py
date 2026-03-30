def format_tool_response(tool_name: str, data: dict) -> str:

    if tool_name == "GET_TRENDING":
        recommendation = data.get("homeRecommendation", {})
        section = None
        for key in ["TrendingOnSocialMedia", "BestSellers", "NewArrival", "TopDeals"]:
            products = (
                recommendation
                .get(key, {})
                .get("message", {})
                .get("data", {})
                .get("productsList")
            )
            if products:
                section = products
                break

        if not section:
            return "No trending products found right now."

        product_lines = "\n".join(
            f"• {p.get('title') or p.get('title_ar') or 'Unknown'}"
            for p in section[:5]
        )
        return f"Here are some trending products:\n{product_lines}"

    if tool_name == "SEARCH_PRODUCTS":
        products = (
            data.get("plp", {}).get("message", {}).get("data", {}).get("productsList")
            or data.get("productsList")
            or []
        )
        if not products:
            return "No products found for your search."

        product_lines = "\n".join(
            f"• {p.get('title') or p.get('title_ar') or 'Unknown'}"
            for p in products[:5]
        )
        return f"Here's what I found:\n{product_lines}"

    if tool_name == "PRODUCT_DETAILS":
        pdp = (
            data.get("pdp", {}).get("message", {}).get("data", {})
            or data.get("product")
            or data
        )
        title = pdp.get("title") or pdp.get("title_ar") or "this product"
        price = pdp.get("price", {}).get("amount", "N/A")
        currency = pdp.get("price", {}).get("currency", "")
        rating = pdp.get("rating", "N/A")
        return (
            f"Here are the details for {title}:\n"
            f"Price: {currency} {price}\n"
            f"Rating: {rating}/5"
        )

    if tool_name == "VIEW_CART":
        cart_data = (
            data.get("viewCartAction", {}).get("message", {}).get("data", {})
            or data.get("data", {})
            or {}
        )
        items = cart_data.get("lineItems") or cart_data.get("items") or []
        if not items:
            return "Your cart is empty."

        lines = []
        for item in items:
            title = item.get("name") or item.get("title") or "Unknown"
            qty = item.get("quantity", 1)
            raw_price = item.get("price")
            if isinstance(raw_price, dict):
                price_val = raw_price.get("amount", "N/A")
                currency = raw_price.get("currency", "")
            elif raw_price is not None:
                price_val = raw_price
                currency = ""
            else:
                price_val = "N/A"
                currency = ""
            lines.append(f"• {title} × {qty} — {currency} {price_val}".strip(" —"))

        total_raw = cart_data.get("totalPrice")
        total_str = ""
        if isinstance(total_raw, dict):
            amount = total_raw.get("centAmount") or total_raw.get("amount", "")
            codes = total_raw.get("currencyCode", "")
            if isinstance(codes, list):
                codes = codes[0] if codes else ""
            total_str = f"\n\nTotal: {codes} {amount}".strip()
        elif total_raw is not None:
            total_str = f"\n\nTotal: {total_raw}"

        summary = f"You have {len(items)} item(s) in your cart:\n" + "\n".join(lines)
        summary += total_str
        return summary

    if tool_name == "ADD_TO_CART":
        success = (
            data.get("addToCartAction", {}).get("message", {}).get("status")
            or data.get("status")
            or ""
        )
        if str(success).lower() in ("success", "200", "ok", "true"):
            return "Product added to your cart successfully! 🛒"
        if "error" not in data:
            return "Product added to your cart! 🛒"
        return "Could not add the product to your cart. Please try again."

    if tool_name == "UPDATE_CART_ITEM":
        success = (
            data.get("updateLineItemAction", {}).get("message", {}).get("status")
            or data.get("status")
            or ""
        )
        # Determine what action was taken from the response or treat no-error as success
        if "error" not in data:
            quantity = (
                data.get("updateLineItemAction", {})
                .get("message", {})
                .get("data", {})
                .get("quantity")
            )
            if quantity == 0:
                return "Item removed from your cart. 🗑️"
            return "Cart updated successfully! 🛒"
        return "Could not update the cart item. Please try again."

    return "Here's what I found."