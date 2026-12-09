# LostLink — 校園失物招領 MVP

使用 Python + Streamlit + SQLite 開發的校園失物招領網站。

## 功能
- 首頁：快速搜尋、依類別瀏覽、統計數字、各功能入口、最新拾獲物品與領取流程說明
- 拾獲物品通報：名稱、描述、類別、拾獲地點、日期、保管地點、照片（可上傳最多 5 張，第一張為封面；支援 JPG/JPEG、PNG、WebP，含手機拍攝的 JPEG）
- 搜尋：名稱／描述／地點關鍵字、類別與狀態篩選
- 管理員密碼保護的認領狀態更新，可直接輸入案件編號搜尋
- 二手拍賣：
  - 登記超過一年仍未認領的物品會列為管理員的「待處理案件」
  - 管理員可隨時將物品上架二手拍並定價、改價或下架（不必等滿一年）
  - 上架中的物品仍會出現在失物招領，失主領回（改為「已認領」）後自動下架
  - 買家留下姓名、電話送出購買意願，系統記錄下單時間；同件商品可多人下單，由管理員決定成交對象
  - 成交後物品從失物招領刪除，並保留成交紀錄（物品、價格、買家、下單／成交時間）
- 討論區（類似 Threads）：
  - 填寫名字即可發文詢問失物，可附最多 4 張圖片（也可以只貼圖）
  - 每篇貼文可回覆，回覆同樣能附圖；可用關鍵字或發文者名字搜尋貼文
  - 管理員在「管理後台 → 💬 討論區留言管理」輸入使用者名字（可部分比對），列出該使用者的所有貼文與回覆，並可刪除（刪除貼文會一併刪除底下回覆，圖片檔也會移除）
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
1. 從首頁或上方選單進入「通報拾獲」，在地圖標記位置、輸入資訊並上傳照片。
2. 在「尋找失物」頁面搜尋關鍵字及篩選，可切換卡片／地圖檢視，點「查看詳情」看完整資訊。
3. 在「管理後台」登入後輸入案件編號，更新認領狀態或上架二手拍。
4. 在「討論區」發文或回覆；管理員在「管理後台」的「討論區留言管理」分頁依名字搜尋並刪除留言。
5. 在「二手拍賣」瀏覽商品並送出購買意願；管理員在案件頁面的「買家清單」選定成交。

## 專案架構
- `app.py`：程式進入點，設定頁面、套用樣式並建立上方導覽列
- `ui/nav.py`：所有頁面的登記處（頁面之間的連結與跳轉）
- `ui/common.py`：共用常數（類別、清大地標）、CSS 樣式與小元件（標題、徽章、照片、討論區貼文）
- `ui/icons.py`：像素風圖示，以 16×16 字元格定義、輸出為 SVG（任意縮放都清晰），外框顏色會跟著淺色／深色主題變化
- `views/`：各頁面，`home.py` 首頁、`search.py` 尋找失物、`report.py` 通報拾獲、`forum.py` 討論區、`market.py` 二手拍賣、`admin.py` 管理後台
- `.streamlit/config.toml`：上傳大小限制、字體（Noto Sans TC）與淺色／深色兩套配色；預設跟隨系統，可在右上角「⋮ → Settings」切換
- `services/database.py`：SQLite 初始化、INSERT、SELECT、UPDATE
- `services/storage.py`：驗證照片、移除 EXIF、儲存及讀取照片
- `tests/test_database.py`：資料庫基本自動化測試
- `tests/test_auction.py`：二手拍（待處理案件、上架、下單、認領自動下架、成交）測試
- `tests/test_forum.py`：討論區（發文、回覆、附圖、依名字搜尋、刪除）測試
- `tests/test_storage.py`：照片格式（JPEG/手機 JPEG/PNG/WebP）驗證與儲存測試
- `data/`：本機執行後自動建立，已被 `.gitignore` 排除

## 注意事項
- **僅適合本機／可信環境的課程 MVP，不應直接公開部署。** SQLite 與照片存在本機磁碟；多使用者正式服務應改用具備持久化資料庫及物件儲存的後端。
- 預設密碼寫在程式碼中，任何能看到原始碼（例如公開 GitHub repo）的人都能得知。正式公開部署時請用 Streamlit secrets 或環境變數改成其他密碼。正式版需要使用者登入、權限控管、管理員操作記錄及濫用防護。
- 討論區目前不需登入，名字由使用者自行填寫，任何人都能用別人的名字發文；管理員依名字搜尋只是方便整理，不代表真實身分。之後加入登入功能時可改為依帳號搜尋。
- 二手拍買家目前不需登入，任何人都能送出購買意願；買家姓名與電話只在管理員頁面顯示。
- 請勿上傳證件或敏感個資。保管地點建議填服務台而非私人地址。
- 圖片經 Pillow 驗證、限制大小，依 EXIF 方向轉正後重新編碼為 JPEG，並移除常見 EXIF/GPS metadata。
