import json
import requests
from .registry import TOOLS

def extract_json(text: str):
    try:
        start = text.find("{")
        end = text.rfind("}") + 1
        if start == -1 or end == 0:
            return None
        return json.loads(text[start:end])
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
            res = requests.get(tool["url"], params=params)
        elif tool["method"] == "POST":
            res = requests.post(tool["url"], json=tool.get("body", {}),
                                headers={"Content-Type": "application/json"})
        else:
            return None

        print("API STATUS:", res.status_code)
        print("API RESPONSE:", res.text[:500])
        if res.status_code != 200:
            return None
        return res.json()
    except Exception as e:
        print("API CALL ERROR:", e)
        return None