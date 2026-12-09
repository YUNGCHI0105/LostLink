"""尋找失物：篩選、卡片／地圖檢視、物品詳情。"""
import folium
import streamlit as st
from streamlit_folium import st_folium

from services.database import search_items
from ui.common import (
    CATEGORIES, NTHU_CENTER, category_badge, esc, md_escape, meta_rows, page_header, raw,
    show_cover, show_item_photos, status_badge,
)

PAGE_SIZE = 12
STATUS_OPTIONS = ['待認領', '已認領', '全部']


def apply_pending_search():
    """首頁等處跳轉過來時帶入的搜尋條件（要在元件建立前寫入 session_state）。"""
    pending = st.session_state.pop('pending_search', None)
    if not pending:
        return
    st.session_state.search_keyword = pending.get('keyword') or ''
    st.session_state.search_category = pending.get('category') or '全部'
    st.session_state.search_status = '待認領'
    st.session_state.search_location = ''
    st.session_state.search_limit = PAGE_SIZE


def gmaps_url(item):
    return f"https://www.google.com/maps/search/?api=1&query={item['lat']},{item['lng']}"


def has_coords(item):
    return item.get('lat') is not None and item.get('lng') is not None


def on_auction(item):
    return item.get('auction_price') is not None and item['status'] == '待認領'


@st.dialog('物品詳情', width='large')
def item_dialog(item):
    left, right = st.columns([1, 1.2], gap='medium')
    with left:
        show_item_photos(item)
    with right:
        st.markdown(f"### {md_escape(item['name'])}")
        st.caption(f"案件編號 No.{item['id']}")
        with st.container(horizontal=True):
            status_badge(item['status'])
            category_badge(item['category'])
        raw(meta_rows([
            ('pin', '拾獲地點', item['found_location']),
            ('calendar', '拾獲日期', item['found_date']),
            ('house', '保管地點', item['storage_location']),
        ], wrap=True))
        if item['description']:
            st.markdown('**描述**')
            st.markdown(md_escape(item['description']))
        if on_auction(item):
            st.info(f"此物品目前也在二手拍賣區出售（NT$ {item['auction_price']}），失主仍可依規定領回。")
        if has_coords(item):
            st.link_button('在 Google Maps 開啟位置', gmaps_url(item), type='primary', width='stretch')
        st.caption('請前往保管地點，依現場人員規定確認所有權後領取。')


def item_card(item):
    with st.container(border=True, key=f"card_item_{item['id']}"):
        show_cover(item)
        with st.container(horizontal=True, gap='small'):
            status_badge(item['status'])
            category_badge(item['category'])
        raw(
            f"<div class='ll-card-title'>{esc(item['name'])}<span class='ll-card-id'>No.{item['id']}</span></div>"
            + meta_rows([
                ('pin', '', item['found_location']),
                ('calendar', '', item['found_date']),
                ('house', '保管', item['storage_location']),
            ])
        )
        if on_auction(item):
            raw(meta_rows([('tag', '二手拍賣中', f"NT$ {item['auction_price']}")]))
        if st.button('查看詳情', key=f"detail_{item['id']}", width='stretch'):
            item_dialog(item)


def card_grid(items):
    limit = st.session_state.setdefault('search_limit', PAGE_SIZE)
    shown = items[:limit]
    for start in range(0, len(shown), 3):
        cols = st.columns(3)
        for col, item in zip(cols, shown[start:start + 3]):
            with col:
                item_card(item)
    if len(items) > limit:
        if st.button(f'載入更多（還有 {len(items) - limit} 筆）', width='stretch'):
            st.session_state.search_limit = limit + PAGE_SIZE
            st.rerun()


def overview_map(items):
    located = [i for i in items if has_coords(i)]
    if not located:
        st.info('目前篩選結果中沒有標記座標的物品。')
        return
    fmap = folium.Map(location=NTHU_CENTER, zoom_start=16)
    for item in located:
        popup_html = (
            f"<b>No.{item['id']} {esc(item['name'])}</b><br>"
            f"狀態：{esc(item['status'])}<br>"
            f"拾獲：{esc(item['found_location'])}<br>"
            f"保管：{esc(item['storage_location'])}"
        )
        folium.Marker(
            [item['lat'], item['lng']],
            popup=folium.Popup(popup_html, max_width=250),
            tooltip=f"No.{item['id']} {esc(item['name'])}（{esc(item['status'])}）",
            icon=folium.Icon(color='blue' if item['status'] == '待認領' else 'green', icon='search'),
        ).add_to(fmap)
    st.caption('藍色標記：待認領　綠色標記：已認領　點擊標記可查看物品資訊')
    st_folium(fmap, height=480, width='100%', key='overview_map', returned_objects=[])


def reset_limit():
    st.session_state.search_limit = PAGE_SIZE


def render():
    from ui import nav

    apply_pending_search()
    page_header('search', '尋找失物', '用關鍵字、類別或地點篩選，找到後前往保管地點領回。', 'FIND')

    with st.container(border=True):
        st.text_input('關鍵字', key='search_keyword', on_change=reset_limit,
                      placeholder='搜尋名稱、描述或地點，例如：耳機、黑色、圖書館')
        c1, c2, c3 = st.columns(3)
        c1.selectbox('類別', ['全部'] + CATEGORIES, key='search_category', on_change=reset_limit)
        c2.selectbox('認領狀態', STATUS_OPTIONS, key='search_status', on_change=reset_limit)
        c3.text_input('拾獲地點', key='search_location', on_change=reset_limit, placeholder='例如：台達館')

    ss = st.session_state
    items = search_items(ss.search_keyword, ss.search_category, ss.search_status, ss.search_location)

    head, toggle = st.columns([3, 1], vertical_alignment='center')
    head.markdown(f'**找到 {len(items)} 筆紀錄**')
    view = toggle.segmented_control('檢視方式', ['卡片', '地圖'], default='卡片', key='search_view',
                                    label_visibility='collapsed', width='stretch')

    if not items:
        st.info('沒有找到符合條件的物品。可以換個關鍵字，或到討論區發文請大家幫忙留意。')
        if st.button('前往討論區發文'):
            st.switch_page(nav.FORUM)
        return

    if view == '地圖':
        overview_map(items)
    else:
        card_grid(items)
