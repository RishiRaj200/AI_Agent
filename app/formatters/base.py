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

    return "Here's what I found."