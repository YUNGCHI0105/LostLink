"""二手拍賣：商品格狀列表與購買意願表單。"""
import re

import streamlit as st

from services.database import add_order, list_auction_items
from ui.common import (
    CATEGORIES, category_badge, esc, md_escape, meta_rows, page_header, raw, show_cover, show_item_photos,
)


def valid_phone(phone):
    digits = re.sub(r'\D', '', phone)
    return bool(re.fullmatch(r'[0-9+\-\s()]+', phone)) and 8 <= len(digits) <= 15


@st.dialog('我想購買', width='large')
def order_dialog(item):
    left, right = st.columns([1, 1.2], gap='medium')
    with left:
        show_item_photos(item)
    with right:
        st.markdown(f"### {md_escape(item['name'])}")
        raw(f"<div class='ll-price'>NT$ {item['auction_price']}</div>")
        category_badge(item['category'])
        raw(meta_rows([('house', '取貨地點', item['storage_location']),
                           ('tag', '案件編號', f"No.{item['id']}")], wrap=True))
        if item['description']:
            st.markdown(md_escape(item['description']))

        if st.session_state.get('ordered_item') == item['id']:
            st.success('已送出！管理員確認後會用電話與您聯繫。')
            return
        with st.form(f"order_{item['id']}", border=False):
            name = st.text_input('姓名 *', max_chars=50)
            phone = st.text_input('電話號碼 *', placeholder='例如：0912345678', max_chars=20)
            st.caption('姓名與電話只有管理員看得到，僅用於聯繫取貨。')
            submitted = st.form_submit_button('送出購買意願', type='primary', width='stretch')
        if submitted:
            if not name.strip() or not phone.strip():
                st.error('請填寫姓名與電話號碼。')
            elif not valid_phone(phone.strip()):
                st.error('電話號碼格式不正確，請輸入 8 到 15 位數字。')
            else:
                try:
                    add_order(item['id'], name, phone)
                except ValueError as exc:
                    st.error(str(exc))
                else:
                    st.session_state.ordered_item = item['id']
                    st.rerun(scope='fragment')


def product_card(item):
    with st.container(border=True, key=f"card_product_{item['id']}"):
        show_cover(item)
        category_badge(item['category'])
        raw(
            f"<div class='ll-card-title'>{esc(item['name'])}<span class='ll-card-id'>No.{item['id']}</span></div>"
            f"<div class='ll-price'>NT$ {item['auction_price']}</div>"
            + meta_rows([('house', '取貨', item['storage_location'])])
        )
        if item['order_count']:
            st.caption(f"已有 {item['order_count']} 人表達購買意願")
        if st.button('我想購買', key=f"buy_{item['id']}", type='primary', width='stretch'):
            st.session_state.pop('ordered_item', None)
            order_dialog(item)


def render():
    page_header('bag', '二手拍賣', '長期無人認領的物品由管理員定價上架，讓它們找到新主人。', 'MARKET')

    with st.expander('購買流程說明'):
        st.markdown(
            '1. 點選商品的「我想購買」，留下姓名與電話。\n'
            '2. 管理員會參考下單時間決定成交對象，並以電話與您聯繫。\n'
            '3. 到取貨地點付款取貨。\n\n'
            '若失主在成交前領回物品，商品會自動下架。'
        )

    with st.container(border=True):
        c1, c2 = st.columns([2, 1])
        keyword = c1.text_input('搜尋商品', placeholder='例如：水壺、外套')
        category = c2.selectbox('類別', ['全部'] + CATEGORIES, key='auction_category')

    items = list_auction_items(keyword, category)
    st.markdown(f'**目前有 {len(items)} 件商品**')
    if not items:
        st.info('目前沒有符合條件的商品，過陣子再來看看吧！')
        return
    for start in range(0, len(items), 3):
        cols = st.columns(3)
        for col, item in zip(cols, items[start:start + 3]):
            with col:
                product_card(item)
