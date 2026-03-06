# CSV 匯入與 Metabase 圖表（iframe 嵌入版）

上傳 CSV 後寫入 PostgreSQL，於頁面顯示資料表格；圖表改為 **Metabase 產出的圖表**，以 iframe 嵌入前端呈現。

## 技術棧

- **後端**：Python 3、FastAPI、psycopg2、httpx
- **前端**：單頁 HTML，以 iframe 嵌入 Metabase 公開圖表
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
3. 頁面顯示「上傳成功」、**資料表格**與 **Metabase 圖表**（iframe 嵌入）
4. 圖表外觀與互動由 Metabase 控制；若要調整請點「在 Metabase 開啟並編輯」，改完後可點「重新載入圖表」更新畫面

## 專案結構

| 路徑 | 說明 |
|------|------|
| `app/main.py` | FastAPI 應用、上傳 API、靜態頁 |
| `app/db.py` | CSV 解析、建表、預覽查詢 |
| `app/metabase_client.py` | Metabase API：session、sync_schema、建立問題、取得查詢結果、取得公開嵌入 URL |
| `app/config.py` | 從 `.env` 讀取設定 |
| `static/index.html` | 上傳表單、表格、Metabase 圖表 iframe、設計自由度說明與「在 Metabase 編輯」引導 |
| `scripts/01-init-databases.sql` | PostgreSQL 初始化（DB、schema、角色） |
| `docker-compose.yml` | PostgreSQL + Metabase 容器定義 |
| `DOCKER_SETUP.md` | Docker 建立與設定說明 |

## 圖表說明（Metabase iframe 嵌入）

- **呈現方式**：上傳成功後後端會建立 Metabase 問題並取得公開嵌入連結（`embed_url`），前端以 iframe 顯示該連結，畫面上看到的是 **Metabase 的圖表**。
- **設計自由度**：圖型、顏色、標題、軸、篩選等均在 Metabase 內設定；在本站僅能控制嵌入區大小、「在 Metabase 開啟並編輯」與「重新載入圖表」。若要調整圖表設計，請至 Metabase 編輯該問題後再重新載入圖表。
- 若嵌入無法顯示，請確認 Metabase 管理員已啟用 **公開分享**（Admin → Settings → Embedding / Public sharing）。

## Metabase 整合（選配）

- 在 `.env` 設定 `METABASE_EMAIL`、`METABASE_PASSWORD`、`METABASE_DATABASE_ID` 後，上傳成功會觸發 schema 同步、建立問題，並取得公開嵌入 URL（`embed_url`）供前端 iframe 使用。
- API 另提供 `GET /api/embed-url/{card_id}` 可單獨取得某張圖卡的嵌入連結。

## 授權與備註

- `.env` 請勿提交版控（建議已列入 `.gitignore`）。
- 錯誤詳情僅寫入後端 log，前端顯示通用錯誤訊息。
