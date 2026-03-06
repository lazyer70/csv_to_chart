# Docker 建立說明（自行建立）

請依下列步驟自行建立 PostgreSQL 與 Metabase 的 Docker 環境。

## 前置需求

- 已安裝 [Docker](https://docs.docker.com/get-docker/) 與 [Docker Compose](https://docs.docker.com/compose/install/)（或 Docker Desktop 內含 Compose）

---

## 一、建立目錄與檔案

在專案根目錄（與 `docker-compose.yml` 同層）已提供 `docker-compose.yml`。  
**帳號密碼等變數改由 `.env` 讀取**，請先複製範例並填入實際值：

```bash
# Windows PowerShell
copy .env.example .env
# 再用編輯器修改 .env 內的 PG_USER、PG_PASSWORD 等
```

請勿將 `.env` 提交版控。

---

## 二、啟動容器

在專案根目錄執行：

```bash
docker compose up -d
```

會啟動：

- **PostgreSQL**：對外 port `5433`（避免與本機既有 5432 衝突），容器內仍為 5432。資料庫 `metabase_uploads`（供上傳 CSV 用）、`metabaseappdb`（供 Metabase 應用資料用）
- **Metabase**：port `3000`，存取 http://localhost:3000

首次啟動 Metabase 約需 1～2 分鐘，可用下面指令看日誌：

```bash
docker compose logs -f metabase
```

看到 `Metabase Initialization COMPLETE` 或網頁可開啟即表示就緒。

---

## 三、在 PostgreSQL 建立 schema 與權限

PostgreSQL 啟動後，需要建立 `uploads` schema 與應用程式用的角色（本應用寫入 CSV 用）。  
請用任何 PostgreSQL 客戶端連到 `localhost:5433`，或使用容器內 `psql`：

```bash
docker compose exec postgres psql -U postgres -d metabase_uploads -f - << 'SQL'
-- 建立存放上傳表格的 schema
CREATE SCHEMA IF NOT EXISTS uploads;

-- 應用程式用角色（後端寫入 CSV 用）：可建表、插資料
CREATE ROLE app_upload WITH LOGIN PASSWORD 'app_upload_password';

GRANT USAGE ON SCHEMA uploads TO app_upload;
GRANT CREATE ON SCHEMA uploads TO app_upload;
ALTER DEFAULT PRIVILEGES IN SCHEMA uploads GRANT ALL ON TABLES TO app_upload;
-- 讓 app_upload 能對自己建立的表 INSERT/SELECT
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA uploads TO app_upload;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA uploads TO app_upload;

-- Metabase 用角色（僅查詢 uploads）：在 Metabase 裡新增資料源時使用此帳號
CREATE ROLE metabase_reader WITH LOGIN PASSWORD 'metabase_reader_password';

GRANT USAGE ON SCHEMA uploads TO metabase_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA uploads TO metabase_reader;
ALTER DEFAULT PRIVILEGES IN SCHEMA uploads GRANT SELECT ON TABLES TO metabase_reader;
SQL
```

**請自行修改密碼**（`app_upload_password`、`metabase_reader_password`），並與後端 `.env`、Metabase 新增資料源時使用的帳密一致。

---

## 四、Metabase 初次設定

1. 瀏覽 http://localhost:3000
2. 依精靈完成「建立管理員帳號」與「偏好設定」。
3. **新增資料源**：  
   Admin（或左上選單）→ **Add database**（或「設定」→「資料庫」）  
   - **Database type**：PostgreSQL  
   - **Host**：若 Metabase 與 PostgreSQL 都在同一 `docker-compose` 內，填 `postgres`；若本機用 Docker 且後端跑在 host，填 `host.docker.internal`（Windows/Mac）或 host 的 IP  
   - **Port**：5432（Metabase 在 Docker 內連 `postgres` 服務，用容器內部 5432 即可）  
   - **Database name**：`metabase_uploads`  
   - **Username**：`metabase_reader`  
   - **Password**：上面設的 `metabase_reader_password`  
   - 儲存後可點「Sync database schema now」或等自動同步，之後 `uploads` schema 下的表會出現在 Metabase。

---

## 五、後端需要的 Metabase 資訊

後端要呼叫 Metabase API 做 schema 同步，需要：

- **Metabase 網址**：例如 `http://localhost:3000`（若後端在 host 跑）
- **API 帳密**：在 Metabase 建立一個管理員或具權限的使用者，在後端 `.env` 填 `METABASE_EMAIL`、`METABASE_PASSWORD`
- **Database ID**：在 Metabase 新增上述 PostgreSQL 資料源後，到 Admin → Databases，點該資料源，網址列會出現 `/admin/databases/1` 之類，`1` 即 database ID；或呼叫 `GET http://localhost:3000/api/database`（需先登入取得 session）查看。把此 ID 填到後端 `.env` 的 `METABASE_DATABASE_ID`。

---

## 六、常用指令

| 目的           | 指令 |
|----------------|------|
| 停止所有服務   | `docker compose down` |
| 只看日誌       | `docker compose logs -f metabase` 或 `docker compose logs -f postgres` |
| 進入 PostgreSQL | `docker compose exec postgres psql -U postgres -d metabase_uploads` |
| 重啟 Metabase  | `docker compose restart metabase` |

---

## 七、Metabase 忘記管理員密碼

若忘記 Metabase 管理員密碼，可用「重設密碼」產生一組一次性 token，在瀏覽器設定新密碼。

1. **先停止 Metabase 容器**（只停 Metabase 即可）：
   ```bash
   docker compose stop metabase
   ```

2. **用同一組環境變數執行一次重設指令**（`你的管理員信箱` 改成你在 Metabase 註冊時用的 email，需與 `.env` 的 `METABASE_EMAIL` 一致）：
   ```bash
   docker compose run --rm --no-deps \
     -e MB_DB_TYPE=postgres \
     -e MB_DB_HOST=postgres \
     -e MB_DB_PORT=5432 \
     -e MB_DB_DBNAME=${MB_DB_DBNAME} \
     -e MB_DB_USER=${PG_USER} \
     -e MB_DB_PASS=${PG_PASSWORD} \
     metabase \
     /app/run_metabase.sh reset-password 你的管理員信箱
   ```
   Windows PowerShell 若變數未帶入，請先設好再執行，或直接把 `.env` 裡的值填進去，例如：
   ```powershell
   $env:MB_DB_DBNAME="metabaseappdb"; $env:PG_USER="postgres"; $env:PG_PASSWORD="你的PG密碼"
   docker compose run --rm --no-deps -e MB_DB_TYPE=postgres -e MB_DB_HOST=postgres -e MB_DB_PORT=5432 -e MB_DB_DBNAME=$env:MB_DB_DBNAME -e MB_DB_USER=$env:PG_USER -e MB_DB_PASS=$env:PG_PASSWORD metabase /app/run_metabase.sh reset-password 你的管理員信箱
   ```
   若上述指令報錯，可改用覆寫 entrypoint 的方式（將 `你的管理員信箱` 改為實際 email）：
   ```bash
   docker compose run --rm --no-deps --entrypoint "" metabase java -jar /app/metabase.jar reset-password 你的管理員信箱
   ```
   （需保留與 postgres 的連線設定，若本機可連 postgres，上述會讀取同專案環境變數。）

3. **看終端機輸出**，會有一行類似：
   ```text
   OK [[[1_xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx]]]
   ```
   複製 `[[[` 與 `]]]` 之間的 **token**（含底線與連字號）。

4. **在瀏覽器開啟**（將 `TOKEN` 換成上一步的 token）：
   ```text
   http://localhost:3000/auth/reset_password/TOKEN
   ```
   若此路徑無法開啟，可試：`http://localhost:3000/auth/resetpassword/TOKEN`

5. **在網頁上設定新密碼**，完成後**重新啟動 Metabase**：
   ```bash
   docker compose start metabase
   ```

之後用新密碼登入，並記得把 `.env` 的 `METABASE_PASSWORD` 改成新密碼，後端 API 才能正常連 Metabase。

---

本專案 PostgreSQL 對外埠為 **5433**（避免與你本機既有的 5432 衝突）。  
後端 `.env` 若連此 Docker 的 PostgreSQL，請設 `PG_HOST=localhost`、`PG_PORT=5433`。

完成以上步驟後，再啟動本專案的 Python 後端與前端，即可使用「上傳 CSV → 同步到 Metabase → 在 Metabase 建圖表」流程。
