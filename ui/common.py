"""各頁面共用的常數、樣式與小元件。"""
import html
import os
import re

import streamlit as st

from services.storage import save_photo, get_photo_path, remove_photo
from ui.icons import category_icon, icon

# 預設管理員密碼。部署到雲端時建議在 Streamlit secrets 或環境變數
# LOSTLINK_ADMIN_PASSWORD 設定其他密碼來覆蓋它。
DEFAULT_ADMIN_PASSWORD = 'NTHUwinsNYCU'

CATEGORIES = ['電子產品', '文具書籍', '衣物配件', '水壺餐具', '錢包證件', '其他']

# 清大校本部中心與常見建築地標座標
NTHU_CENTER = (24.7947, 120.9932)
CUSTOM_LOCATION = '自訂位置（直接點擊地圖標記）'
NTHU_LANDMARKS = {
    CUSTOM_LOCATION: None,
    '第一綜合大樓': (24.794705807078028, 120.99449421716523),
    '第二綜合大樓': (24.794419509751595, 120.99311877786148),
    '第三綜合大樓': (24.794937109690196, 120.99340187111459),
    '第四綜合大樓': (24.795748992983285, 120.99673942883558),
    '旺宏館': (24.795820499988714, 120.99489694221215),
    '台積館': (24.786594203694733, 120.9882941412914),
    '台達館': (24.79595195885704, 120.99213527109295),
    '劉炯朗館': (24.794954999972404, 120.99216941339357),
    '竹師教育學院大樓': (24.785790564632883, 120.99133745757197),
    '教育館': (24.7958055, 120.99372558455855),
    '人文社會學院': (24.790023551273812, 120.98907045336696),
    '文學館': (24.790541620869526, 120.99010835941007),
    '物理館': (24.79416844664807, 120.99232086847978),
    '化學館': (24.796527643980053, 120.9960085008816),
    '化工館': (24.79635466983985, 120.99509293462565),
    '工程一館': (24.795037563790164, 120.99607061770172),
    '工科館': (24.791097106798826, 120.9909088219242),
    '材料科技館': (24.79670783792552, 120.99179157345137),
    '生命科學一館': (24.789598579329024, 120.99010143898012),
    '生命科學二館': (24.789236149394537, 120.98973574904238),
    '生醫工程及環境科學館': (24.78923790994201, 120.99133333064857),
    '綠能大樓': (24.790731527620284, 120.99141943601478),
    '創新育成大樓': (24.78623202696856, 120.98875893563314),
    '蒙民偉樓': (24.7935261081478, 120.99195658088104),
    '文物館': (24.785990741692608, 120.99056926283197),
    '清華名人堂': (24.793913689885656, 120.99306345360812),
    '水木生活中心': (24.79236731335777, 120.9939628296942),
    '風雲樓': (24.792182990523646, 120.99489178694215),
    '小吃部': (24.793154109900644, 120.99308810669703),
    '校友體育館': (24.795867333598586, 120.98971180967519),
    '體育館': (24.793651119068688, 120.99157492472712),
    '宿舍一區服務中心': (24.791068434043666, 120.99385542439002),
    '宿舍二區服務中心': (24.79118851620362, 120.99536492427676),
}

# 色彩只用「主色」與「半透明主色」，其餘文字顏色用透明度表現，
# 讓同一份 CSS 在淺色與深色主題下都好看。
CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Silkscreen:wght@400;700&display=swap');

:root {
  --ll-blue: #0095F6;
  --ll-blue-deep: #0062B8;
  --ll-tint: rgba(0, 149, 246, .10);
  --ll-tint-strong: rgba(0, 149, 246, .18);
  --ll-pixel: 'Silkscreen', 'Noto Sans TC', monospace;
}

/* ---------- 版面 ---------- */
.block-container { max-width: 1180px; padding-top: 5rem; padding-bottom: 3rem; }
h1, h2, h3, h4 { letter-spacing: -.01em; }
.ll-icon { display: inline-block; vertical-align: -0.2em; flex-shrink: 0; }

/* ---------- 首頁大標 ---------- */
.st-key-hero {
  background:
    radial-gradient(circle at 88% 12%, rgba(255, 255, 255, .28) 0, transparent 38%),
    linear-gradient(135deg, #0077D9 0%, #0095F6 50%, #5CC2FF 100%);
  color: #fff; padding: 2.4rem 2.4rem 1.9rem; border-radius: 22px;
  box-shadow: 0 14px 40px rgba(0, 120, 220, .22);
}
.ll-hero-brand { display: flex; align-items: center; gap: .9rem; }
.ll-hero-logo {
  background: #fff; color: #0B2540; border-radius: 14px; padding: .45rem; line-height: 0;
  box-shadow: 4px 4px 0 rgba(0, 40, 90, .25);
}
.ll-hero-title { font-family: var(--ll-pixel); font-size: 2.5rem; line-height: 1; color: #fff; letter-spacing: .02em; }
.ll-hero-kicker { font-family: var(--ll-pixel); font-size: .8rem; letter-spacing: .18em; color: rgba(255, 255, 255, .8); }
.ll-hero-sub { color: #fff; font-size: 1.12rem; font-weight: 500; margin: 1rem 0 .7rem; opacity: .95; }
.st-key-hero [data-testid="stForm"] { padding: 0; }
.st-key-hero [data-testid="stTextInput"] input { font-size: 1.02rem; color: #0B2540; caret-color: #0095F6; }
.st-key-hero [data-testid="stTextInput"] input::placeholder { color: #6B8199; opacity: 1; }
.st-key-hero [data-testid="stTextInput"] > div > div { background: #fff; border-color: #fff; }
.st-key-hero [data-testid="stFormSubmitButton"] button {
  background: #0B2540; border-color: #0B2540; color: #fff;
}
.st-key-hero [data-testid="stButtonGroup"] button {
  background: rgba(255, 255, 255, .16); color: #fff; border-color: rgba(255, 255, 255, .45);
}
.st-key-hero [data-testid="stButtonGroup"] button:hover { background: rgba(255, 255, 255, .3); }

/* ---------- 各頁標題 ---------- */
.ll-page-header { display: flex; align-items: center; gap: 1rem; margin: .2rem 0 1.2rem; }
.ll-page-icon {
  width: 3.4rem; height: 3.4rem; border-radius: 16px; flex-shrink: 0;
  display: flex; align-items: center; justify-content: center; background: var(--ll-tint);
}
.ll-kicker { font-family: var(--ll-pixel); font-size: .72rem; letter-spacing: .2em; color: var(--ll-blue); }
.ll-page-title { font-size: 1.85rem; font-weight: 800; line-height: 1.2; letter-spacing: -.01em; }
.ll-page-sub { opacity: .65; font-size: .95rem; margin-top: .2rem; }

/* ---------- 區塊小標 ---------- */
.ll-section { display: flex; align-items: baseline; gap: .7rem; margin: .4rem 0 .2rem; }
.ll-section-title { font-size: 1.3rem; font-weight: 800; }
.ll-section-kicker { font-family: var(--ll-pixel); font-size: .7rem; letter-spacing: .18em; color: var(--ll-blue); }

/* ---------- 卡片 ---------- */
div[class*="st-key-card_"] { transition: box-shadow .18s ease, transform .18s ease; }
div[class*="st-key-card_"]:hover { box-shadow: 0 10px 28px rgba(0, 120, 220, .16); transform: translateY(-2px); }
div[class*="st-key-card_"] [data-testid="stImage"] img {
  aspect-ratio: 1 / 1; object-fit: cover; width: 100%; border-radius: 10px;
}
.ll-card-title { font-weight: 700; font-size: 1.04rem; line-height: 1.35; margin: .1rem 0 .2rem; }
.ll-card-id { font-family: var(--ll-pixel); font-size: .72rem; opacity: .5; margin-left: .25rem; }
.ll-meta { font-size: .88rem; line-height: 1.6; }
.ll-meta-row { display: flex; align-items: center; gap: .45rem; margin: .15rem 0; }
.ll-meta-row .ll-label { opacity: .6; flex-shrink: 0; }
.ll-meta-row .ll-value { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ll-meta.ll-wrap .ll-value { white-space: normal; }
.ll-price { font-family: var(--ll-pixel); color: var(--ll-blue); font-size: 1.45rem; line-height: 1.2; margin: .2rem 0; }
.ll-no-photo {
  aspect-ratio: 1 / 1; width: 100%; border-radius: 10px; background: var(--ll-tint);
  display: flex; align-items: center; justify-content: center; margin-bottom: 1rem;
}

/* ---------- 功能入口 ---------- */
.ll-feature-icon {
  width: 3.6rem; height: 3.6rem; border-radius: 16px; background: var(--ll-tint);
  display: flex; align-items: center; justify-content: center;
}
.ll-feature-kicker { font-family: var(--ll-pixel); font-size: .68rem; letter-spacing: .18em; color: var(--ll-blue); margin-top: .9rem; }
.ll-feature-title { font-weight: 800; font-size: 1.15rem; margin-top: .1rem; }
.ll-feature-desc { opacity: .65; font-size: .9rem; min-height: 2.8rem; margin: .3rem 0 .5rem; }

/* ---------- 步驟說明 ---------- */
.ll-step { display: flex; gap: .85rem; align-items: flex-start; }
.ll-step-num {
  flex-shrink: 0; width: 2.3rem; height: 2.3rem; border-radius: 8px; background: var(--ll-blue); color: #fff;
  font-family: var(--ll-pixel); font-size: 1rem; display: flex; align-items: center; justify-content: center;
  box-shadow: 3px 3px 0 var(--ll-tint-strong);
}
.ll-step-title { font-weight: 700; }
.ll-step-desc { opacity: .65; font-size: .9rem; }

/* ---------- 討論區（頭像外圈仿 IG 限時動態） ---------- */
.ll-author { display: flex; align-items: center; gap: .7rem; margin-bottom: .4rem; }
.ll-avatar-ring {
  padding: 2px; border-radius: 50%; flex-shrink: 0;
  background: linear-gradient(45deg, #5CC2FF, #0095F6 45%, #0062B8);
}
.ll-avatar {
  width: 2.3rem; height: 2.3rem; border-radius: 50%; color: #fff; font-weight: 700;
  display: flex; align-items: center; justify-content: center; border: 2px solid rgba(255, 255, 255, .9);
}
.ll-author-name { font-weight: 700; line-height: 1.2; }
.ll-author-time { opacity: .5; font-size: .8rem; }

/* ---------- 頁尾 ---------- */
.ll-footer { opacity: .5; font-size: .8rem; text-align: center; margin-top: 3rem; }
.ll-footer b { font-family: var(--ll-pixel); font-weight: 400; letter-spacing: .1em; }
</style>
"""

AVATAR_COLORS = ['#0095F6', '#0062B8', '#00A3A3', '#3D5AFE', '#1E88E5', '#00897B', '#5C6BC0', '#0277BD']


def get_admin_password():
    """依序讀取 Streamlit secrets、環境變數，最後才使用預設密碼。"""
    try:
        secret = st.secrets.get('LOSTLINK_ADMIN_PASSWORD')
    except Exception:  # 沒有 secrets.toml 時 st.secrets 會拋出例外
        secret = None
    return secret or os.environ.get('LOSTLINK_ADMIN_PASSWORD') or DEFAULT_ADMIN_PASSWORD


def inject_css():
    st.html(CSS)


def raw(html_str, target=st):
    """輸出自訂 HTML。st.html 會濾掉 <svg>，所以含像素圖示的片段改用 markdown 的 HTML 模式。
    內容必須是單行、且所有使用者輸入都已經過 esc()。"""
    target.markdown(html_str, unsafe_allow_html=True)


def esc(text):
    """HTML 跳脫（用於自訂 HTML 中的使用者輸入）。"""
    return html.escape(str(text if text is not None else ''))


def md_escape(text):
    """讓使用者輸入的文字照原樣顯示（不被當成 Markdown 語法），並保留換行。"""
    escaped = re.sub(r'([\\`*_{}\[\]()#+\-.!|>~<:$])', r'\\\1', text)
    return escaped.replace('\n', '  \n')


def page_header(icon_name, title, subtitle='', kicker=''):
    sub = f'<div class="ll-page-sub">{esc(subtitle)}</div>' if subtitle else ''
    kick = f'<div class="ll-kicker">{esc(kicker)}</div>' if kicker else ''
    raw(f'<div class="ll-page-header"><div class="ll-page-icon">{icon(icon_name, 36)}</div>'
            f'<div>{kick}<div class="ll-page-title">{esc(title)}</div>{sub}</div></div>')


def section_title(title, kicker=''):
    kick = f'<span class="ll-section-kicker">{esc(kicker)}</span>' if kicker else ''
    raw(f'<div class="ll-section"><span class="ll-section-title">{esc(title)}</span>{kick}</div>')


def meta_rows(rows, wrap=False):
    """rows: [(icon_name, label, value), ...]，label 可為空字串。回傳 HTML。"""
    out = []
    for icon_name, label, value in rows:
        lab = f'<span class="ll-label">{esc(label)}</span>' if label else ''
        out.append(f'<div class="ll-meta-row">{icon(icon_name, 16)}{lab}'
                   f'<span class="ll-value">{esc(value)}</span></div>')
    return f'<div class="ll-meta{" ll-wrap" if wrap else ""}">{"".join(out)}</div>'


def footer():
    raw('<div class="ll-footer"><b>LOSTLINK</b> · 校園失物招領課程示範版 · '
            '請勿上傳證件或含敏感個資的影像</div>')


def status_badge(status):
    st.badge(status, color='orange' if status == '待認領' else 'green')


def category_badge(category):
    st.badge(category, color='blue')


# ---------------------------------------------------------------------------
# 照片
# ---------------------------------------------------------------------------

def save_photos(files, max_photos):
    """儲存多張上傳圖片；任何一張失敗就把已存的刪掉並拋出 ValueError。"""
    files = list(files or [])
    if len(files) > max_photos:
        raise ValueError(f'最多只能附 {max_photos} 張圖片')
    saved = []
    try:
        for f in files:
            saved.append(save_photo(f))
    except ValueError as exc:
        for name in saved:
            remove_photo(name)
        raise ValueError(f'{f.name}：{exc}') from exc
    return saved


def item_photo_paths(item):
    return [p for p in (get_photo_path(name) for name in item.get('photos') or []) if p]


def show_cover(item):
    """卡片用封面圖（由 CSS 固定成正方形，仿 IG 貼文格）。"""
    paths = item_photo_paths(item)
    if paths:
        st.image(str(paths[0]), width='stretch')
    else:
        raw(f"<div class='ll-no-photo'>{category_icon(item.get('category'), 64)}</div>")


def show_item_photos(item):
    """詳細頁：第一張大圖，其餘以縮圖排在下方。"""
    paths = item_photo_paths(item)
    if not paths:
        st.caption('沒有可顯示的照片')
        return
    st.image(str(paths[0]), width='stretch')
    if len(paths) > 1:
        cols = st.columns(max(len(paths) - 1, 4))
        for col, path in zip(cols, paths[1:]):
            col.image(str(path), width='stretch')


def show_photo_row(filenames):
    if not filenames:
        return
    # 至少切 3 欄，避免只有一張圖時被放大到整個版面寬
    cols = st.columns(max(len(filenames), 3))
    for col, name in zip(cols, filenames):
        path = get_photo_path(name)
        if path:
            col.image(str(path), width='stretch')


# ---------------------------------------------------------------------------
# 討論區
# ---------------------------------------------------------------------------

def show_forum_entry(author, created_at, content, photos, extra=''):
    """顯示一則貼文或回覆：頭像、作者、時間、內容、圖片。"""
    name = (author or '').strip()
    color = AVATAR_COLORS[sum(map(ord, name)) % len(AVATAR_COLORS)]
    raw(
        f'<div class="ll-author"><div class="ll-avatar-ring">'
        f'<div class="ll-avatar" style="background:{color}">{esc(name[:1] or "?")}</div></div>'
        f'<div><div class="ll-author-name">{esc(name)}</div>'
        f'<div class="ll-author-time">{esc(created_at)}{esc(extra)}</div></div></div>'
    )
    if content:
        st.markdown(md_escape(content))
    show_photo_row(photos)
