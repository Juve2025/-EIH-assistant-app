from pathlib import Path
import base64

import streamlit as st
from components.sidebar import render_sidebar
from components.chat import render_chat
from components.report_generator import render_report_generator
from components.uploader import render_uploader

APP_DIR = Path(__file__).resolve().parent
BANNER_B64 = base64.b64encode((APP_DIR / "assets" / "banner.png").read_bytes()).decode()
LOGO_B64 = base64.b64encode((APP_DIR / "assets" / "logo.png").read_bytes()).decode()

# Page setup
st.set_page_config(
    page_title="EIH AI Platform",
    layout="wide"
)

# Load CSS
with open(APP_DIR / "styles.css", encoding="utf-8") as f:
    st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

# Sidebar
tool = render_sidebar()

st.markdown('<div class="eih-shell">', unsafe_allow_html=True)
st.markdown(
    f"""
    <section class="eih-topbar">
      <div class="eih-brandlock">
        <img src="data:image/png;base64,{LOGO_B64}" alt="EIH logo" />
        <div>
          <span class="eih-kicker">Ethiopian Investment Holding</span>
          <h1>EIH Assistant</h1>
          <p>AI workspace for sovereign investment analysis, research, and executive reporting.</p>
        </div>
      </div>
      <div class="eih-topbar-meta">
        <span>Live Manus progress</span>
        <span>{tool}</span>
        <span>Export-ready output</span>
      </div>
    </section>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    f"""
    <section class="eih-command-deck">
      <div class="eih-command-main">
        <span class="eih-overview-label">Institutional Focus</span>
        <h2>One workspace for the analysis EIH teams need every day.</h2>
        <p>
          Use the platform for investment memoranda, sector scans, risk reviews, and board-ready deliverables,
          with a calmer interface designed more like a serious AI product than a public website.
        </p>
        <div class="eih-command-tags">
          <span>Investment Intelligence</span>
          <span>Sector Research</span>
          <span>Risk Review</span>
          <span>Report Export</span>
        </div>
      </div>
      <div class="eih-command-side">
        <div class="eih-command-card">
          <span>Active Workspace</span>
          <strong>{tool}</strong>
        </div>
        <div class="eih-command-card">
          <span>Priority Sectors</span>
          <strong>Agriculture, logistics, energy, ICT, manufacturing, health</strong>
        </div>
        <div class="eih-command-card eih-command-card-image">
          <img src="data:image/png;base64,{BANNER_B64}" alt="EIH brand" />
        </div>
      </div>
    </section>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <section class="eih-sector-band">
      <span>Agriculture & Food Security</span>
      <span>Manufacturing & Industrialisation</span>
      <span>Mining & Processing</span>
      <span>Transport & Logistics</span>
      <span>Real Estate & Tourism</span>
      <span>Energy</span>
      <span>Health Services</span>
      <span>ICT & Technology</span>
    </section>
    """,
    unsafe_allow_html=True,
)

# Routing
if tool == "Chat Assistant":
    render_chat()

elif tool == "Warehouse Query":
    st.markdown(
        """
        <section class="eih-section">
          <div class="eih-section-head">
            <h2 class="eih-section-title">Warehouse Query</h2>
            <p class="eih-section-copy">Operational inventory intelligence will land here next.</p>
          </div>
          <div class="eih-note">This workspace is reserved for structured stock, movement, and facility-level analysis.</div>
        </section>
        """,
        unsafe_allow_html=True,
    )

elif tool == "Document Comparison":
    st.markdown(
        """
        <section class="eih-section">
          <div class="eih-section-head">
            <h2 class="eih-section-title">Document Comparison</h2>
            <p class="eih-section-copy">Use this zone later for side-by-side review, variance detection, and narrative deltas.</p>
          </div>
          <div class="eih-note">The UI shell is ready. The comparison engine can be connected next without redesigning the layout.</div>
        </section>
        """,
        unsafe_allow_html=True,
    )

elif tool == "Report Generator":
    render_report_generator()

# File uploader (global)
render_uploader()
st.markdown("</div>", unsafe_allow_html=True)
