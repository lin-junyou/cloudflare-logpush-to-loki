"""
Cloudflare Logpush Receiver
接收 Cloudflare Logpush 資料並轉發至 Loki
"""

import gzip
import json
import os
import re
from typing import Dict, List, Any
from datetime import datetime, timezone
import traceback

from fastapi import FastAPI, Request, HTTPException, Header
import httpx
import uvicorn

app = FastAPI(title="Cloudflare Logpush Receiver")

# 環境變數配置
LOGPUSH_TOKEN = os.getenv("LOGPUSH_TOKEN", "your-secret-token-here")
LOKI_URL = os.getenv("LOKI_URL", "http://loki:3100")
LOKI_PUSH_ENDPOINT = f"{LOKI_URL}/loki/api/v1/push"


def decompress_gzip(data: bytes) -> str:
    """解壓 gzip 資料"""
    try:
        return gzip.decompress(data).decode("utf-8")
    except Exception:
        # 如果不是 gzip 格式，直接當作純文字處理
        return data.decode("utf-8")


def parse_ndjson(content: str) -> List[Dict[str, Any]]:
    """解析 NDJSON 格式 (每行一個 JSON)"""
    logs = []
    for line in content.strip().split("\n"):
        if line.strip():
            try:
                logs.append(json.loads(line))
            except json.JSONDecodeError as e:
                print(f"⚠️  JSON 解析失敗: {e} - Line: {line[:100]}")
                continue
    return logs


def parse_user_agent(ua: str) -> Dict[str, str]:
    """
    解析 User-Agent 字符串，提取瀏覽器、操作系統、是否為爬蟲
    返回: {"browser": "Chrome", "os": "Windows", "is_bot": "false"}
    """
    ua = ua.lower()

    # 檢測爬蟲/機器人
    bot_patterns = [
        r'bot', r'crawler', r'spider', r'scraper', r'curl', r'wget',
        r'python-requests', r'go-http-client', r'java/', r'axios',
        r'feedfetcher', r'slurp', r'monitoring', r'uptime'
    ]
    is_bot = "true" if any(re.search(pattern, ua) for pattern in bot_patterns) else "false"

    # 檢測瀏覽器（按優先級排序，避免誤判）
    browser = "unknown"
    if 'edg/' in ua or 'edge/' in ua:
        browser = "edge"
    elif 'opr/' in ua or 'opera' in ua:
        browser = "opera"
    elif 'chrome/' in ua and 'safari/' in ua:
        browser = "chrome"
    elif 'firefox/' in ua:
        browser = "firefox"
    elif 'safari/' in ua and 'chrome/' not in ua:
        browser = "safari"
    elif 'msie' in ua or 'trident/' in ua:
        browser = "ie"
    elif is_bot == "true":
        browser = "bot"

    # 檢測操作系統
    os_type = "unknown"
    if 'windows' in ua or 'win64' in ua or 'win32' in ua:
        os_type = "windows"
    elif 'android' in ua:
        os_type = "android"
    elif 'iphone' in ua or 'ipad' in ua or 'ipod' in ua:
        os_type = "ios"
    elif 'mac os x' in ua or 'macintosh' in ua:
        os_type = "macos"
    elif 'linux' in ua:
        os_type = "linux"
    elif 'cros' in ua:
        os_type = "chromeos"

    return {
        "browser": browser,
        "os": os_type,
        "is_bot": is_bot
    }


def extract_labels(log: Dict[str, Any]) -> Dict[str, str]:
    """
    提取重要欄位作為 Loki Labels (索引)
    - zone: ZoneName
    - status: EdgeResponseStatus (轉為 string)
    - country: ClientCountry (地圖必需)
    - method: ClientRequestMethod
    - host: ClientRequestHost
    - path: ClientRequestPath (用於路徑分析)
    - device_type: ClientDeviceType (裝置類型：desktop/mobile/tablet)
    - browser: 瀏覽器類型 (Chrome/Safari/Firefox/Edge...)
    - os: 操作系統 (Windows/macOS/iOS/Android...)
    - is_bot: 是否為爬蟲/機器人 (true/false)
    - security_action: SecurityActions (主要安全動作)
    """
    # 提取路徑（移除 query string）
    uri = str(log.get("ClientRequestURI", "/"))
    path = uri.split("?")[0] if "?" in uri else uri

    # 解析 User-Agent
    user_agent = str(log.get("ClientRequestUserAgent", ""))
    ua_info = parse_user_agent(user_agent) if user_agent else {"browser": "unknown", "os": "unknown", "is_bot": "false"}

    # 提取 SecurityActions (取第一個動作,如果是數組的話)
    security_actions = log.get("SecurityActions", [])
    if isinstance(security_actions, list) and len(security_actions) > 0:
        security_action = str(security_actions[0])
    elif isinstance(security_actions, str):
        security_action = security_actions
    else:
        security_action = "none"

    return {
        "job": "cloudflare",
        "zone": str(log.get("ZoneName", "unknown")),
        "status": str(log.get("EdgeResponseStatus", "0")),
        "country": str(log.get("ClientCountry", "unknown")).upper(),  # ISO 國家代碼需大寫
        "method": str(log.get("ClientRequestMethod", "unknown")),
        "host": str(log.get("ClientRequestHost", "unknown")),
        "path": path,  # 路徑（不含 query string）
        "device_type": str(log.get("ClientDeviceType", "unknown")),  # 裝置類型（desktop/mobile/tablet）
        "browser": ua_info["browser"],  # 瀏覽器（chrome/safari/firefox...）
        "os": ua_info["os"],  # 操作系統（windows/macos/ios/android...）
        "is_bot": ua_info["is_bot"],  # 是否為爬蟲（true/false）
        "security_action": security_action,  # 主要安全動作（allow/block/challenge...）
    }


def convert_to_loki_format(logs: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    轉換為 Loki Push API 格式
    格式參考: https://grafana.com/docs/loki/latest/api/#push-log-entries-to-loki
    """
    from collections import defaultdict

    # Group logs by label set (Loki requires logs with same labels to be in one stream)
    grouped_streams = defaultdict(list)

    for log in logs:
        # 提取 timestamp (EdgeStartTimestamp 已經是奈秒級)
        timestamp_ns = log.get("EdgeStartTimestamp", 0)
        # Loki 需要奈秒級 timestamp，EdgeStartTimestamp 已經是奈秒，直接轉為字串
        if timestamp_ns:
            timestamp_ns = str(int(timestamp_ns))
        else:
            # 如果沒有 timestamp，使用當前時間
            timestamp_ns = str(int(datetime.now(timezone.utc).timestamp() * 1_000_000_000))

        # 提取 labels
        labels = extract_labels(log)

        # 將完整 log 作為 line (保留所有細節供查詢)
        log_line = json.dumps(log, ensure_ascii=False)

        # Group by label set (convert dict to hashable tuple)
        label_key = tuple(sorted(labels.items()))
        grouped_streams[label_key].append([timestamp_ns, log_line])

    # Convert grouped streams to Loki format
    streams = []
    for label_tuple, values in grouped_streams.items():
        labels = dict(label_tuple)
        streams.append({
            "stream": labels,
            "values": values
        })

    return {"streams": streams}


@app.get("/")
async def root():
    """健康檢查"""
    return {"status": "ok", "service": "cloudflare-logpush-receiver"}


@app.get("/health")
async def health():
    """健康檢查"""
    return {"status": "healthy"}


@app.post("/cloudflare/logpush")
async def receive_logpush(
    request: Request,
    x_logpush_token: str = Header(None, alias="X-Logpush-Token")
):
    """
    接收 Cloudflare Logpush 資料
    - 驗證 Token
    - 解壓 gzip
    - 解析 NDJSON
    - 轉換為 Loki 格式
    - 推送到 Loki
    """
    try:
        # 1. 驗證 Token
        if x_logpush_token != LOGPUSH_TOKEN:
            print(f"❌ Token 驗證失敗: {x_logpush_token}")
            raise HTTPException(status_code=401, detail="Unauthorized: Invalid token")

        # 2. 讀取 body
        body = await request.body()
        if not body:
            raise HTTPException(status_code=400, detail="Empty body")

        print(f"📦 收到 {len(body)} bytes 資料")

        # 3. 解壓 (如果是 gzip)
        content = decompress_gzip(body)
        print(f"📄 解壓後 {len(content)} bytes")

        # 4. 解析 NDJSON
        logs = parse_ndjson(content)
        if not logs:
            print("⚠️  未解析到任何 log")
            return {"status": "ok", "logs_received": 0}

        print(f"✅ 解析到 {len(logs)} 條 logs")

        # 5. 轉換為 Loki 格式
        loki_payload = convert_to_loki_format(logs)

        # 6. 推送到 Loki
        async with httpx.AsyncClient() as client:
            response = await client.post(
                LOKI_PUSH_ENDPOINT,
                json=loki_payload,
                headers={"Content-Type": "application/json"},
                timeout=30.0
            )

            if response.status_code != 204:
                print(f"⚠️  Loki 回應異常: {response.status_code} - {response.text}")
                raise HTTPException(
                    status_code=500,
                    detail=f"Loki push failed: {response.status_code}"
                )

        print(f"🚀 成功推送 {len(logs)} 條 logs 到 Loki")

        return {
            "status": "ok",
            "logs_received": len(logs),
            "loki_status": "pushed"
        }

    except HTTPException:
        raise
    except Exception as e:
        print(f"💥 處理失敗: {e}")
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"Internal error: {str(e)}")


if __name__ == "__main__":
    print("🚀 啟動 Cloudflare Logpush Receiver...")
    print(f"📍 Loki URL: {LOKI_URL}")
    print(f"🔑 Token: {'已設定' if LOGPUSH_TOKEN != 'your-secret-token-here' else '⚠️ 請設定環境變數 LOGPUSH_TOKEN'}")

    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8080,
        log_level="info"
    )
