TOOLS = {
    "GET_TRENDING": {
        "method": "POST",
        "url": "https://headless.logixal.com/products/VT/homeRecommendation",
        "body": {
            "homeRecommendation": {
                "body": {
                    "0": {"stateVar": "TopDeals", "datakey": "PrimeDeals"},
                    "1": {"stateVar": "PrimeDeals", "datakey": "TopDeals"},
                    "2": {"stateVar": "Categories", "datakey": "PrimeDeals"},
                    "3": {"stateVar": "TrendingOnSocialMedia", "datakey": "TrendingOnSocialMedia"},
                    "4": {"stateVar": "NewArrival", "datakey": "NewArrival"},
                    "5": {"stateVar": "BestSellers", "datakey": "BestSellers"}
                }
            }
        }
    }
}