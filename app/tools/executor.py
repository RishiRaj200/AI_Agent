import json
import copy
import requests
from .registry import TOOLS

def extract_json(text: str):
    try:
        start = text.find("{")
        end = text.rfind("}") + 1
        if start == -1 or end == 0:
            return None
        candidate = text[start:end]
        return json.loads(candidate)
    except Exception:
        pass

    try:
        decoder = json.JSONDecoder()
        idx = text.find("{")
        if idx == -1:
            return None
        obj, _ = decoder.raw_decode(text, idx)
        return obj
    except Exception as e:
        print("JSON parse error:", e)
        print("RAW RESPONSE:", text)
        return None

def call_tool(tool_name: str, params: dict = {}):
    tool = TOOLS.get(tool_name)
    if not tool:
        return {"error": "Unknown tool"}
    try:
        if tool["method"] == "GET":
            res = requests.get(tool["url"], params=params, timeout=10)

        elif tool["method"] == "POST":
            body = copy.deepcopy(tool.get("body", {}))

            if tool_name == "SEARCH_PRODUCTS" and "searchTerm" in params:
                if params["searchTerm"] == "bags":
                    params["searchTerm"] = params["searchTerm"].replace("bags", "bag")
                if params["searchTerm"] == "handbags":
                    params["searchTerm"] = params["searchTerm"].replace("handbags", "handbag")
                body["plp"]["body"]["searchTerm"] = params["searchTerm"]

            elif tool_name == "PRODUCT_DETAILS":
                body["productDetails"]["body"]["productId"] = params.get("productId", "")

            elif tool_name == "VIEW_CART":
                body["viewCartAction"]["body"]["cartId"] = params.get("cartId", "")

            elif tool_name == "ADD_TO_CART":
                body["addToCartAction"]["body"]["cartId"] = params.get("cartId", "")
                body["addToCartAction"]["body"]["customerId"] = params.get("customerId", "")
                body["addToCartAction"]["body"]["productId"] = str(params.get("productId", ""))
                body["addToCartAction"]["body"]["quantity"] = int(params.get("quantity", 1))
                variant_id = params.get("variantId")
                body["addToCartAction"]["body"]["variantId"] = int(variant_id) if variant_id is not None else None

            elif tool_name == "UPDATE_CART_ITEM":
                body["updateLineItemAction"]["body"]["cartId"] = params.get("cartId", "")
                body["updateLineItemAction"]["body"]["lineItemId"] = str(params.get("lineItemId", ""))
                body["updateLineItemAction"]["body"]["quantity"] = int(params.get("quantity", 1))

            res = requests.post(
                tool["url"],
                json=body,
                headers={"Content-Type": "application/json"},
                timeout=10,
            )
        else:
            return None

        print("API STATUS:", res.status_code)
        print("API RESPONSE:", res.text[:500])

        if res.status_code != 200:
            return None

        return res.json()

    except requests.exceptions.Timeout:
        print("API CALL TIMEOUT")
        return {"error": "timeout"}
    except Exception as e:
        print("API CALL ERROR:", e)
        return None