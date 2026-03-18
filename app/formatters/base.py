def format_tool_response(tool_name: str, data: dict) -> str:
    if tool_name == "GET_TRENDING":
        recommendation = data.get("homeRecommendation", {})
        section = (
            recommendation.get("TrendingOnSocialMedia", {}).get("message", {}).get("data", {}).get("productsList") or
            recommendation.get("BestSellers", {}).get("message", {}).get("data", {}).get("productsList") or
            recommendation.get("NewArrival", {}).get("message", {}).get("data", {}).get("productsList") or
            recommendation.get("TopDeals", {}).get("message", {}).get("data", {}).get("productsList") or
            []
        )
        if not section:
            return "No trending products found right now."
        product_lines = "\n".join(
            f"• {p.get('title') or p.get('title_ar', 'Unknown')}"
            for p in section[:5]
        )
        return f"Here are some trending products:\n{product_lines}"

    return "Here's what I found."