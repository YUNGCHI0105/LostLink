"""首頁：快速搜尋、統計數字、各功能入口、最新拾獲物品與領取流程。"""
import streamlit as st

from services.database import get_stats, search_items
from ui.common import CATEGORIES, esc, meta_rows, raw, section_title, show_cover
from ui.icons import icon

FEATURES = [
    ('SEARCH', 'search', 'FIND', '尋找失物', '用關鍵字、類別、地點搜尋，地圖上看物品在哪裡。', '開始搜尋'),
    ('REPORT', 'camera', 'REPORT', '通報拾獲', '撿到東西？拍照、標記地點，幫它找到主人。', '我要通報'),
    ('FORUM', 'chat', 'COMMUNITY', '討論區', '描述遺失經過、詢問物品下落，大家一起幫忙找。', '進入討論區'),
    ('MARKET', 'bag', 'MARKET', '二手拍賣', '久無人認領的物品以優惠價格重新找到新主人。', '逛逛商品'),
]

STEPS = [
    ('搜尋物品', '在「尋找失物」用關鍵字或地圖找到你的東西，記下案件編號。'),
    ('確認保管地點', '查看物品目前的保管處，可一鍵開啟 Google Maps 導航。'),
    ('現場確認領回', '攜帶學生證到保管地點，依現場人員規定確認所有權後領取。'),
]


def hero():
    from ui import nav

    with st.container(key='hero'):
        raw(f'<div class="ll-hero-brand"><div class="ll-hero-logo">{icon("search", 44)}</div>'
                f'<div><div class="ll-hero-kicker">NTHU LOST &amp; FOUND</div>'
                f'<div class="ll-hero-title">LostLink</div></div></div>'
                f'<div class="ll-hero-sub">讓每一件遺失的物品，都能更快回到主人身邊。</div>')
        with st.form('home_search', border=False):
            c1, c2 = st.columns([5, 1], vertical_alignment='bottom')
            keyword = c1.text_input('搜尋失物', placeholder='想找什麼？例如：耳機、黑色雨傘、台達館',
                                    label_visibility='collapsed')
            submitted = c2.form_submit_button('搜尋', width='stretch')
        if submitted:
            nav.go_search(keyword=keyword.strip())
        category = st.pills('依類別瀏覽', CATEGORIES, key='home_category', label_visibility='collapsed')
        if category:
            nav.go_search(category=category)


def stats_row():
    stats = get_stats()
    cols = st.columns(4)
    cols[0].metric('待認領物品', stats['unclaimed'], border=True, help='目前仍在等待失主領回的物品')
    cols[1].metric('本週新登記', stats['new_this_week'], border=True, help='最近 7 天內通報的物品')
    cols[2].metric('已歸還失主', stats['claimed'], border=True, help='已由失主認領的物品')
    cols[3].metric('討論區貼文', stats['posts'], border=True)


def feature_cards():
    from ui import nav

    section_title('你想做什麼？', 'START HERE')
    cols = st.columns(len(FEATURES))
    for col, (page_name, icon_name, kicker, title, desc, action) in zip(cols, FEATURES):
        with col, st.container(border=True, key=f'card_feature_{page_name}'):
            raw(f'<div class="ll-feature-icon">{icon(icon_name, 40)}</div>'
                    f'<div class="ll-feature-kicker">{kicker}</div>'
                    f'<div class="ll-feature-title">{title}</div>'
                    f'<div class="ll-feature-desc">{desc}</div>')
            if st.button(action, key=f'go_{page_name}', width='stretch',
                         type='primary' if page_name == 'SEARCH' else 'secondary'):
                st.switch_page(getattr(nav, page_name))


def recent_items():
    from ui import nav

    items = search_items(status='待認領')[:4]
    head, link = st.columns([4, 1], vertical_alignment='bottom')
    with head:
        section_title('最新拾獲物品', 'NEW ARRIVALS')
    if not items:
        st.info('目前沒有待認領的物品。撿到東西了嗎？到「通報拾獲」登記一下吧！')
        return
    link.page_link(nav.SEARCH, label='查看全部 →')
    cols = st.columns(4)
    for col, item in zip(cols, items):
        with col, st.container(border=True, key=f"card_recent_{item['id']}"):
            show_cover(item)
            raw(f"<div class='ll-card-title'>{esc(item['name'])}"
                    f"<span class='ll-card-id'>No.{item['id']}</span></div>"
                    + meta_rows([('pin', '', item['found_location']), ('calendar', '', item['found_date'])]))
            if st.button('查看', key=f"recent_{item['id']}", width='stretch'):
                nav.go_search(keyword=item['name'])


def how_to_claim():
    section_title('如何領回失物', 'HOW IT WORKS')
    with st.container(border=True):
        cols = st.columns(len(STEPS))
        for n, (col, (title, desc)) in enumerate(zip(cols, STEPS), start=1):
            raw(target=col, html_str=f'<div class="ll-step"><div class="ll-step-num">{n}</div>'
                     f'<div><div class="ll-step-title">{title}</div>'
                     f'<div class="ll-step-desc">{desc}</div></div></div>')


def render():
    hero()
    st.write('')
    stats_row()
    st.write('')
    feature_cards()
    st.write('')
    recent_items()
    st.write('')
    how_to_claim()
    st.caption('這是本機課程示範版。請勿上傳含敏感個資的證件影像；正式公開前需要更完整的使用者驗證與管理制度。'
               '管理員請由上方「管理後台」登入。')
