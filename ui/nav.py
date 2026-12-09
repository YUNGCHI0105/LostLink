"""所有頁面的登記處。其他頁面要連結或跳轉時從這裡取用 Page 物件。"""
import streamlit as st

from views import admin, forum, home, market, report, search

HOME = st.Page(home.render, title='首頁', url_path='home', default=True)
SEARCH = st.Page(search.render, title='尋找失物', url_path='search')
REPORT = st.Page(report.render, title='通報拾獲', url_path='report')
FORUM = st.Page(forum.render, title='討論區', url_path='forum')
MARKET = st.Page(market.render, title='二手拍賣', url_path='market')
ADMIN = st.Page(admin.render, title='管理後台', url_path='admin')

PAGES = [HOME, SEARCH, REPORT, FORUM, MARKET, ADMIN]


def go_search(keyword='', category=None):
    """從其他頁面帶著搜尋條件跳到「尋找失物」。"""
    st.session_state.pending_search = {'keyword': keyword, 'category': category}
    st.switch_page(SEARCH)
