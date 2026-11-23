# LostLink — 校園失物招領 MVP

使用 Python + Streamlit + SQLite 開發的校園失物招領網站。

## 功能
- 拾獲物品通報：名稱、描述、類別、拾獲地點、日期、保管地點、照片（支援 JPG/JPEG、PNG、WebP，含手機拍攝的 JPEG）
- 搜尋：名稱／描述／地點關鍵字、類別與狀態篩選
- 管理員密碼保護的認領狀態更新
- 本機 SQLite 永久儲存紀錄、照片存於 `data/uploads/`

## 安裝（macOS / Linux）
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
export LOSTLINK_ADMIN_PASSWORD='請自行設定強密碼'  # 選填，未設定時使用預設密碼
python -m streamlit run app.py
```

## 安裝（Windows PowerShell）
```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:LOSTLINK_ADMIN_PASSWORD='請自行設定強密碼'  # 選填，未設定時使用預設密碼
python -m streamlit run app.py
```

瀏覽器開啟 `http://localhost:8501`。

## 管理員密碼
預設密碼為 `NTHUwinsNYCU`。程式依序讀取以下來源，第一個有值的會被採用：
1. Streamlit secrets 的 `LOSTLINK_ADMIN_PASSWORD`（Streamlit Community Cloud 可在 App settings → Secrets 填入 `LOSTLINK_ADMIN_PASSWORD = "你的密碼"`）
2. 環境變數 `LOSTLINK_ADMIN_PASSWORD`
3. 預設密碼 `NTHUwinsNYCU`

## 測試
```bash
python -m unittest discover -s tests -v
```

## 使用順序
1. 左側選擇「通報拾獲」，輸入資訊並上傳照片。
2. 在「尋找失物」頁面搜尋關鍵字及篩選。
3. 在「管理狀態」輸入管理員密碼與案件編號，更新認領狀態。

## 專案架構
- `app.py`：Streamlit 畫面與事件處理
- `services/database.py`：SQLite 初始化、INSERT、SELECT、UPDATE
- `services/storage.py`：驗證照片、移除 EXIF、儲存及讀取照片
- `tests/test_database.py`：資料庫基本自動化測試
- `tests/test_storage.py`：照片格式（JPEG/手機 JPEG/PNG/WebP）驗證與儲存測試
- `data/`：本機執行後自動建立，已被 `.gitignore` 排除

## 注意事項
- **僅適合本機／可信環境的課程 MVP，不應直接公開部署。** SQLite 與照片存在本機磁碟；多使用者正式服務應改用具備持久化資料庫及物件儲存的後端。
- 預設密碼寫在程式碼中，任何能看到原始碼（例如公開 GitHub repo）的人都能得知。正式公開部署時請用 Streamlit secrets 或環境變數改成其他密碼。正式版需要使用者登入、權限控管、管理員操作記錄及濫用防護。
- 請勿上傳證件或敏感個資。保管地點建議填服務台而非私人地址。
- 圖片經 Pillow 驗證、限制大小，依 EXIF 方向轉正後重新編碼為 JPEG，並移除常見 EXIF/GPS metadata。
