"""LostLink — run with: streamlit run app.py"""
import streamlit as st

from services.database import init_db
from ui import nav
from ui.common import footer, inject_css
from ui.icons import favicon

st.set_page_config(page_title='LostLink | 校園失物招領', page_icon=favicon(), layout='wide')
init_db()
inject_css()

page = st.navigation(nav.PAGES, position='top')
page.run()
footer()
