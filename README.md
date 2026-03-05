# CSV 匯入與圖表

上傳 CSV 後寫入 PostgreSQL，於頁面顯示資料表格與圖表；可選整合 Metabase 同步 schema 並建立問題連結。

## 技術棧

- **後端**：Python 3、FastAPI、psycopg2、httpx
- **前端**：單頁 HTML + Chart.js、chartjs-plugin-datalabels
- **資料庫**：PostgreSQL（Docker 或自建）
- **選配**：Metabase（Docker）

## 前置需求

- Python 3（建議 3.10+）
- Docker 與 Docker Compose（若用專案內 PostgreSQL + Metabase）
- 已安裝 PostgreSQL 時，Docker 的 Postgres 會使用 port 5433 避免衝突

## 快速開始

### 1. 環境變數

複製 `.env.example` 為 `.env`，並填入實際值（帳號密碼等）。詳見 [.env.example](.env.example)。

```bash
# Windows
copy .env.example .env
```

### 2. 啟動 PostgreSQL 與 Metabase（Docker）

依 [DOCKER_SETUP.md](DOCKER_SETUP.md) 建立並啟動容器，並在 PostgreSQL 執行 init 腳本建立 `uploads` schema 與 `app_upload`、`metabase_reader` 角色。

```bash
docker compose up -d
```

### 3. 安裝 Python 依賴並啟動後端

```bash
pip install -r requirements.txt
python run.py
```

後端預設為 http://localhost:8000。

### 4. 使用流程

1. 開啟 http://localhost:8000
2. 選擇 CSV 檔案並上傳
3. 頁面顯示「上傳成功」與**資料表格**
4. 點擊 **「📊 產生圖表」** 顯示圖表
5. 若 CSV 具「組織名稱」+「科目名稱」或「科目明細」欄位，會出現檢視模式與 checkbox 切換（以科目為主／以單位為主）

## 專案結構

| 路徑 | 說明 |
|------|------|
| `app/main.py` | FastAPI 應用、上傳 API、靜態頁 |
| `app/db.py` | CSV 解析、建表、預覽查詢 |
| `app/metabase_client.py` | Metabase API：session、sync_schema、建立問題、取得查詢結果 |
| `app/config.py` | 從 `.env` 讀取設定 |
| `static/index.html` | 上傳表單、表格、圖表、檢視模式與 checkbox |
| `scripts/01-init-databases.sql` | PostgreSQL 初始化（DB、schema、角色） |
| `docker-compose.yml` | PostgreSQL + Metabase 容器定義 |
| `DOCKER_SETUP.md` | Docker 建立與設定說明 |

## 圖表說明

- **資料來源**：圖表由前端使用上傳後回傳的 `preview_rows`（後端自 PostgreSQL 查詢）繪製，不依賴 Metabase 即時查詢。
- **檢視模式**：若偵測到「組織名稱」與「科目名稱」或「科目明細」，可切換「以科目名稱為主」或「以單位為主」，並用 checkbox 選擇要顯示的項目；顏色依項目在清單中的順序固定。
- **數值**：支援負數（Y 軸自動含零線）；長條上方可顯示數值標籤。

## Metabase 整合（選配）

- 在 `.env` 設定 `METABASE_EMAIL`、`METABASE_PASSWORD`、`METABASE_DATABASE_ID` 後，上傳成功會觸發 schema 同步並在 Metabase 建立一個問題（表格型）。
- 回傳的 `question_url` 可於前端顯示「在 Metabase 開啟」連結；圖表仍由前端 Chart.js 繪製，非 Metabase 嵌入。

## 授權與備註

- `.env` 請勿提交版控（建議已列入 `.gitignore`）。
- 錯誤詳情僅寫入後端 log，前端顯示通用錯誤訊息。
