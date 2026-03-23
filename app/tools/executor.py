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
                body["plp"]["body"]["searchTerm"] = params["searchTerm"]

            elif tool_name == "PRODUCT_DETAILS":
                body["productDetails"]["body"]["productId"] = params.get("productId", "")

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