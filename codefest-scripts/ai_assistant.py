"""
台智雲 LLM Tool Calling — 雙北通勤可及性地圖智慧助理
endpoint: /api/models/conversation  (X-API-KEY header, 非 Bearer)
response: resp["tool_calls"]  (非 OpenAI choices 結構)
"""

import json
import requests
from typing import Any

API_KEY  = "bf3c97af-ea08-4286-8dc3-9467fd216b9b"
BASE_URL = "https://api-ams.twcc.ai/api"
CONV_URL = f"{BASE_URL}/models/conversation"
MODEL    = "llama3.3-ffm-70b-32k-chat"   # notebook 確認 32k，非 16k

HEADERS = {
    "accept": "application/json",
    "X-API-KEY": API_KEY,
    "content-type": "application/json",
}

PARAMETERS = {
    "max_new_tokens": 512,
    "temperature": 0.1,
    "top_k": 100,
    "top_p": 0.93,
}

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "show_isochrone_map",
            "description": "顯示捷運/公車/台鐵站的步行等時圈地圖",
            "parameters": {
                "type": "object",
                "properties": {
                    "station": {"type": "string",  "description": "站名，例如：板橋、台北、新店"},
                    "minutes": {"type": "integer", "description": "步行分鐘數（5/10/15）"},
                    "mode":    {"type": "string",  "enum": ["mrt","bus","rail"], "description": "交通類型"}
                },
                "required": ["station", "minutes"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "show_accident_heatmap",
            "description": "顯示行人交通事故熱點地圖（A1/A2 事故資料）",
            "parameters": {
                "type": "object",
                "properties": {
                    "district": {"type": "string",  "description": "行政區，例如：信義區。留空表示全市"},
                    "year":     {"type": "integer", "description": "年份，例如：2024"}
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "show_od_flow",
            "description": "顯示捷運通勤 OD 分時流量，呈現起訖站間的乘客流量",
            "parameters": {
                "type": "object",
                "properties": {
                    "origin":      {"type": "string",  "description": "起始站，例如：台北車站"},
                    "destination": {"type": "string",  "description": "目的站，例如：信義安和"},
                    "hour":        {"type": "integer", "description": "小時 0-23，例如：8 代表早上 8 點"}
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "show_population_gap",
            "description": "顯示日夜間人口差異與捷運服務缺口地圖",
            "parameters": {
                "type": "object",
                "properties": {
                    "district": {"type": "string", "description": "行政區，留空表示全市"}
                },
                "required": []
            }
        }
    }
]

SYSTEM_PROMPT = (
    "你是雙北通勤可及性地圖的智慧助理。"
    "使用者會用中文詢問通勤、捷運、行人安全、人口分布等問題。"
    "請根據使用者的問題，呼叫對應的工具來顯示正確的地圖或圖表。"
    "如果問題模糊，選擇最相關的工具並使用合理的預設值。"
)


def call_llm(messages: list, use_tools: bool = True) -> dict:
    payload: dict[str, Any] = {
        "model": MODEL,
        "messages": messages,
        "parameters": PARAMETERS,
        "stream": False,
    }
    if use_tools:
        payload["tools"] = TOOLS

    resp = requests.post(CONV_URL, headers=HEADERS, json=payload, timeout=60)
    resp.raise_for_status()
    return resp.json()


def route_query(user_input: str) -> dict:
    """
    輸入自然語言，回傳 { action, params } 給前端。
    例：{ "action": "show_isochrone_map", "params": { "station": "板橋", "minutes": 10 } }
    """
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user",   "content": user_input}
    ]
    response = call_llm(messages)

    # conversation endpoint 的 tool_calls 在頂層，非 choices 結構
    tool_calls = response.get("tool_calls", [])
    if tool_calls:
        tc = tool_calls[0]
        args_raw = tc["function"].get("arguments", "{}")
        args = json.loads(args_raw) if isinstance(args_raw, str) else args_raw
        return {"action": tc["function"]["name"], "params": args}

    # fallback：AI 直接回文字
    text = (response.get("content")
            or response.get("message", {}).get("content", "")
            or str(response))
    return {"action": "show_text", "params": {"message": text}}


# --- 測試 ---
if __name__ == "__main__":
    tests = [
        "板橋走路到捷運要多久？",
        "信義區哪裡容易發生行人事故？",
        "早上八點台北車站到信義安和有多少人？",
        "哪些地方白天人很多但晚上沒有捷運服務？",
    ]
    for q in tests:
        print(f"\n問：{q}")
        try:
            print(f"→ {route_query(q)}")
        except requests.HTTPError as e:
            print(f"HTTP {e.response.status_code}: {e.response.text[:200]}")
        except Exception as e:
            print(f"ERR: {e}")
