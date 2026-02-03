# Cloudflare Logpush to Loki 監控堆疊

完整的 Cloudflare Logpush 監控方案，包含地圖視覺化與進階安全分析。

## 架構

```
Cloudflare (Logpush) → FastAPI Receiver → Loki → Grafana
```

## Dashboard 預覽

![Grafana Dashboard](Screenshot.png)

## 功能特色

### 1. 長期登入功能

- 一年免重新登入 (365 天)
- 自動 Token 輪替
- 適合長期監控部署

### 2. 進階 Dashboard (17 大面板)

#### 基礎監控

- **全球流量地圖** - 視覺化流量來源國家
- **即時流量計** - RPS 監控 (綠/黃/紅閾值)
- **Cache 命中率** - Gauge 顯示快取效能
- **WAF 攔截戰情** - 防火牆阻擋趨勢
- **延遲熱圖** - Origin 回應時間分布 (P99)
- **Top 10 攻擊者** - 顯示產生最多 403/409 錯誤的 IP
- **流量頻寬** - 每秒傳輸量 (Bytes/s)

#### 多域名分析

- **Top 10 熱門路徑** - 顯示各域名的熱門路徑（自動移除 query string）
- **API 請求趨勢** - 分析 /api/_ 和 /v_/\* 路徑的請求（依 HTTP Method 分組）
- **裝置類型分布** - 圓餅圖顯示 Desktop/Mobile/Tablet 比例
- **Top 10 流量來源 ASN** - 顯示主要流量來源的自治系統編號
- **HTTP 狀態碼分布** - 各域名的狀態碼分布（依時間趨勢）

#### 瀏覽器指紋分析

- **瀏覽器分布** - 圓餅圖顯示訪客使用的瀏覽器類型 (Chrome/Safari/Firefox/Edge 等)
- **操作系統分布** - 圓餅圖顯示訪客使用的作業系統 (Windows/macOS/iOS/Android 等)
- **機器人流量占比** - Gauge 顯示爬蟲/機器人流量比例
- **瀏覽器流量趨勢** - 時間序列圖顯示各瀏覽器的流量變化
- **瀏覽器 & 操作系統組合** - Top 15 瀏覽器與操作系統的組合分析

### 3. 資料保留

- Loki 自動保留 2 年日誌 (730 天)
- 自動清理過期資料

## 快速開始

### 前置需求

- Docker & Docker Compose
- Cloudflare 帳號 (已啟用 Logpush)

### 1. 設定環境變數

建立 `.env` 檔案:

```bash
# Logpush 驗證 Token (自訂一組強密碼)
LOGPUSH_TOKEN=your-strong-secret-token-here

# Grafana 管理員帳密
GRAFANA_ADMIN_USER=admin
GRAFANA_ADMIN_PASSWORD=your-admin-password
```

### 2. 啟動服務

```bash
# 啟動所有服務
docker-compose up -d

# 查看日誌
docker-compose logs -f receiver
```

### 3. 設定 Cloudflare Logpush

在 Cloudflare Dashboard 設定 Logpush Job:

**Destination URL:**

```
http://your-server-ip:8080/cloudflare/logpush
```

**Custom Headers:**

```
X-Logpush-Token: your-strong-secret-token-here
```

**Dataset:** HTTP Requests

**必要欄位 (確保包含以下欄位):**

- `EdgeStartTimestamp` - 時間戳記
- `ZoneName` - 區域名稱
- `EdgeResponseStatus` - HTTP 狀態碼
- `ClientCountry` - 國家代碼
- `ClientRequestMethod` - HTTP 方法
- `ClientRequestHost` - 請求的域名
- `ClientRequestURI` - 請求的完整路徑
- `ClientDeviceType` - 裝置類型
- `ClientRequestUserAgent` - User-Agent (用於瀏覽器指紋分析)
- `ClientIP` - 客戶端 IP
- `ClientAsn` - 自治系統編號（ASN 分析）
- `EdgeResponseBytes` - 回應大小
- `OriginResponseTime` - 源站回應時間
- `CacheCacheStatus` - 快取狀態
- `FirewallMatchesActions` - 防火牆動作

### 4. 訪問 Grafana

```
URL: http://localhost:3000
帳號: admin (或你設定的 GRAFANA_ADMIN_USER)
密碼: admin (或你設定的 GRAFANA_ADMIN_PASSWORD)
```

Dashboard 位於: **Cloudflare → Cloudflare Advanced Analytics**

## 服務端點

| 服務     | 端點                  | 說明           |
| -------- | --------------------- | -------------- |
| Receiver | http://localhost:8080 | Logpush 接收器 |
| Loki     | http://localhost:3100 | 日誌儲存 API   |
| Grafana  | http://localhost:3000 | 視覺化介面     |

## 健康檢查

```bash
# 檢查 Receiver 狀態
curl http://localhost:8080/health

# 檢查 Loki 狀態
curl http://localhost:3100/ready

# 檢查 Grafana 狀態
curl http://localhost:3000/api/health
```

## 目錄結構

```
.
├── docker-compose.yml          # Docker Compose 配置
├── .env.example               # 環境變數範例檔
├── README.md                  # 本文件
├── SPEC.md                    # 專案規格文件
├── receiver/                  # FastAPI 接收器
│   ├── Dockerfile
│   ├── main.py               # 主程式（含 User-Agent 解析）
│   └── requirements.txt
└── config/
    ├── loki-config.yaml      # Loki 配置 (2年 retention)
    └── grafana/
        ├── datasources.yml   # Loki Datasource 配置
        ├── dashboards.yml    # Dashboard Provisioning
        └── dashboards/
            └── cloudflare_advanced.json  # 進階 Dashboard (17 面板)
```

## Dashboard 說明

### 如何使用域名篩選器

1. 打開 Dashboard 後，在頂部可以看到「域名」下拉選單
2. 可以選擇：
   - **All** - 顯示所有域名的資料
   - **tiss.org.tw** - 只顯示 tiss.org.tw 的資料
   - **tiss.app** - 只顯示 tiss.app 的資料
   - **tiss.dev** - 只顯示 tiss.dev 的資料
3. 可以多選域名進行比較
4. 所有相關面板會自動根據選擇的域名進行篩選

### 面板說明

#### 基礎監控面板

**即時流量計 (Stat)**

- 顯示當前 RPS (每秒請求數)
- 綠色: < 100 RPS
- 黃色: 100-500 RPS
- 紅色: > 500 RPS

**全球流量地圖 (Geomap)**

- 根據 `ClientCountry` 欄位繪製
- 圓圈大小代表流量多寡
- 顏色深淺表示請求密度

**Cache 命中率 (Gauge)**

- 計算公式: `HIT / (HIT + MISS + 其他) * 100%`
- 紅色: < 50%
- 黃色: 50-80%
- 綠色: > 80%

**WAF 攔截戰情 (Time Series)**

- 顯示 `FirewallMatchesActions` 不等於 `allow` 的請求
- 區分不同攔截動作 (block, challenge, etc.)

**延遲熱圖 (Heatmap)**

- 顯示 `OriginResponseTime` 的 P99 值
- 顏色越紅代表延遲越高

**Top 10 攻擊者 (Table)**

- 列出產生最多 403/409 錯誤的 IP
- 點擊 IP 可跳轉到 IP 查詢網站

**流量頻寬 (Graph)**

- 根據 `EdgeResponseBytes` 計算
- 單位: Bytes/s

#### 多域名分析面板

**Top 10 熱門路徑 (Table)**

- 顯示請求量最高的 10 個路徑
- 自動移除 query string（如 `?id=123`）
- 按域名分組顯示
- 顏色標示請求次數（綠→黃→紅）

**API 請求趨勢 (Time Series)**

- 自動篩選 API 路徑（`/api/*` 和 `/v1/*`, `/v2/*` 等）
- 依 HTTP Method 分組（GET, POST, PUT, DELETE 等）
- 依域名顯示不同顏色線條
- 適合監控 API 使用情況

**裝置類型分布 (Pie Chart)**

- 圓餅圖顯示訪客使用的裝置類型
- Desktop - 桌面電腦
- Mobile - 手機
- Tablet - 平板

**Top 10 流量來源 ASN (Table)**

- ASN (Autonomous System Number) 是網路供應商的識別碼
- 幫助識別流量來源（如：中華電信、Google Cloud 等）
- 適合分析 CDN、爬蟲、攻擊來源

**HTTP 狀態碼分布 (Time Series)**

- 顯示各域名的 HTTP 狀態碼趨勢
- 2xx: 成功
- 3xx: 重定向
- 4xx: 客戶端錯誤
- 5xx: 伺服器錯誤
- 堆疊圖顯示，便於比較各狀態碼佔比

#### 瀏覽器指紋分析面板

**瀏覽器分布 (Pie Chart)**

- 圓餅圖顯示訪客使用的瀏覽器類型
- 自動從 User-Agent 解析
- 支援識別：Chrome、Safari、Firefox、Edge、Opera、IE 等
- 特別標示機器人流量

**操作系統分布 (Pie Chart)**

- 圓餅圖顯示訪客使用的作業系統
- 自動從 User-Agent 解析
- 支援識別：Windows、macOS、iOS、Android、Linux、ChromeOS 等

**機器人流量占比 (Gauge)**

- 顯示爬蟲/機器人流量占總流量的百分比
- 自動識別常見爬蟲 User-Agent (bot, crawler, spider, curl, wget 等)
- 紅色: > 50% (異常高)
- 黃色: 20-50% (偏高)
- 綠色: < 20% (正常)

**瀏覽器流量趨勢 (Time Series)**

- 時間序列圖顯示各瀏覽器的流量變化
- 可觀察不同瀏覽器的使用趨勢
- 適合分析瀏覽器兼容性問題

**瀏覽器 & 操作系統組合 (Table)**

- 顯示 Top 15 瀏覽器與操作系統的組合
- 例如：Chrome + Windows、Safari + iOS、Firefox + Linux 等
- 幫助識別特定的使用者群體
- 可用於檢測異常的瀏覽器/OS 組合（可能是攻擊或爬蟲）

## 故障排除

### Receiver 無法連接 Loki

```bash
# 檢查 Loki 是否正常運行
docker-compose logs loki

# 重啟服務
docker-compose restart receiver
```

### Grafana 一直被登出

確認 `docker-compose.yml` 中包含以下環境變數:

```yaml
- GF_AUTH_LOGIN_MAXIMUM_LIFETIME_DAYS=365
- GF_AUTH_TOKEN_ROTATION_INTERVAL_MINUTES=1440
- GF_SECURITY_COOKIE_SECURE=false
```

### Dashboard 沒有資料

1. 確認 Cloudflare Logpush 已設定並運行
2. 檢查 Receiver 是否收到資料:
   ```bash
   docker-compose logs -f receiver
   ```
3. 確認 Loki 有收到 logs:
   ```bash
   curl 'http://localhost:3100/loki/api/v1/query?query={job="cloudflare"}'
   ```

### 地圖沒有顯示資料

- 確認 Cloudflare Logpush 欄位包含 `ClientCountry`
- 檢查 country label 是否為大寫 ISO 國家代碼 (如: US, CN, JP)
- 嘗試使用 LogQL 查詢:
  ```
  sum by (country) (count_over_time({job="cloudflare"}[5m]))
  ```

## 進階設定

### 調整 Retention 期限

目前預設為 2 年 (17520h)。若需調整，編輯 `config/loki-config.yaml`:

```yaml
limits_config:
  retention_period: 8760h # 改為 1 年 (365 天)
  # 或 4380h = 6 個月
  # 或 2190h = 3 個月
```

### 自訂 Dashboard

1. 在 Grafana UI 修改 Dashboard
2. 點擊右上角 "Share" → "Export" → "Save to file"
3. 覆蓋 `config/grafana/dashboards/cloudflare_advanced.json`
4. 重啟 Grafana: `docker-compose restart grafana`

### 域名分析使用案例

#### 案例 1: 比較各域名的流量

1. 在域名篩選器選擇「All」
2. 查看「Top 10 熱門路徑」，可以看到所有域名的熱門路徑
3. 查看「HTTP 狀態碼分布」，比較各域名的錯誤率

#### 案例 2: 單獨分析某個域名

1. 在域名篩選器只選擇「tiss.org.tw」
2. 所有面板會只顯示該域名的資料
3. 適合專注調查特定網站的問題

#### 案例 3: API 監控

1. 查看「API 請求趨勢」面板
2. 觀察各 HTTP Method 的使用量
3. 發現異常的 POST/DELETE 請求激增可能代表攻擊

#### 案例 4: 裝置類型分析

1. 查看「裝置類型分布」圓餅圖
2. 如果 Mobile 佔比過高，考慮優化手機版體驗
3. 如果出現異常的 unknown 類型，可能是爬蟲或機器人

#### 案例 5: 瀏覽器指紋分析

1. 查看「瀏覽器分布」和「操作系統分布」了解用戶群體
2. 查看「機器人流量占比」，如果比例過高可能遭受爬蟲攻擊
3. 查看「瀏覽器 & 操作系統組合」，找出異常組合
   - 例如：大量 "bot + unknown" 組合可能是惡意爬蟲
   - 例如：過時的 "IE + Windows" 組合可能需要提示升級
4. 使用「瀏覽器流量趨勢」觀察特定瀏覽器的流量變化
   - 突然出現大量某種瀏覽器流量可能是攻擊行為

### 當前 Labels (索引欄位)

目前系統已提取以下 Labels 作為索引:

```python
def extract_labels(log: Dict[str, Any]) -> Dict[str, str]:
    return {
        "job": "cloudflare",
        "zone": str(log.get("ZoneName", "unknown")),              # 區域名稱
        "status": str(log.get("EdgeResponseStatus", "0")),        # HTTP 狀態碼
        "country": str(log.get("ClientCountry", "unknown")),      # 國家代碼 (地圖用)
        "method": str(log.get("ClientRequestMethod", "unknown")), # HTTP 方法
        "host": str(log.get("ClientRequestHost", "unknown")),     # 請求域名
        "path": path,                                             # 路徑 (移除 query string)
        "device_type": str(log.get("ClientDeviceType", "unknown")), # 裝置類型
        "browser": ua_info["browser"],                            # 瀏覽器 (User-Agent 解析)
        "os": ua_info["os"],                                      # 操作系統 (User-Agent 解析)
        "is_bot": ua_info["is_bot"],                             # 是否為爬蟲 (User-Agent 解析)
    }
```

### 新增自訂 Labels

如需新增自訂 Labels，編輯 `receiver/main.py:102` 的 `extract_labels` 函數，然後重新建置:

```bash
docker-compose up -d --build receiver
```

## 安全建議

1. **修改預設密碼**
   - 更改 `.env` 中的 `GRAFANA_ADMIN_PASSWORD`
   - 使用強密碼作為 `LOGPUSH_TOKEN`

2. **啟用 HTTPS**
   - 在生產環境使用 Nginx/Caddy 作為 reverse proxy
   - 設定 SSL 憑證

3. **限制訪問來源**
   - 在 Firewall 限制只允許 Cloudflare IP 訪問 Receiver
   - Cloudflare IP 範圍: https://www.cloudflare.com/ips/

4. **定期更新**
   ```bash
   docker-compose pull
   docker-compose up -d
   ```

## 效能優化

### 高流量環境

如果每秒超過 1000 requests，建議:

1. 調整 Receiver worker 數量 (編輯 `receiver/main.py`):

   ```python
   uvicorn.run(app, host="0.0.0.0", port=8080, workers=4)
   ```

2. 增加 Loki Ingester 資源 (編輯 `docker-compose.yml`):
   ```yaml
   loki:
     deploy:
       resources:
         limits:
           memory: 2G
   ```

## 支援

如有問題請開 Issue 或查看 Grafana/Loki 官方文件:

- Grafana Docs: https://grafana.com/docs/grafana/latest/
- Loki Docs: https://grafana.com/docs/loki/latest/
- Cloudflare Logpush: https://developers.cloudflare.com/logs/logpush/
