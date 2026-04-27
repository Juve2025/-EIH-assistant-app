from pathlib import Path

import streamlit as st
from backend_client import DEFAULT_BACKEND_URL

APP_DIR = Path(__file__).resolve().parents[1]

def render_sidebar():
    with st.sidebar:
        st.image(str(APP_DIR / "assets" / "logo.png"), width=150)
        st.markdown("### EIH Platform")
        st.caption("Executive intelligence surfaces for research, reports, and export-ready deliverables.")

        if "backend_url" not in st.session_state:
            st.session_state.backend_url = DEFAULT_BACKEND_URL

        st.session_state.backend_url = st.text_input(
            "Backend URL",
            value=st.session_state.backend_url,
            help="FastAPI base URL, for example http://127.0.0.1:8000",
        ).strip() or DEFAULT_BACKEND_URL

        st.caption("Workspace")

        tool = st.radio(
            "Select Tool",
            [
                "Chat Assistant",
                "Warehouse Query",
                "Document Comparison",
                "Report Generator"
            ]
            ,
            label_visibility="collapsed",
        )

        st.markdown("---")
        st.caption("Delivery")
        st.markdown(
            """
            - Live Manus progress
            - PDF, Word, and PPT export
            - Shared backend workspace
            """
        )

    return tool
