import streamlit as st

def render_uploader():
    st.markdown(
        """
        <section class="eih-section">
          <div class="eih-section-head">
            <h2 class="eih-section-title">Reference Files</h2>
            <p class="eih-section-copy">Bring supporting documents into the workspace so future modules can analyze and compare them.</p>
          </div>
        """,
        unsafe_allow_html=True,
    )

    uploaded_file = st.file_uploader(
        "Upload document",
        type=["pdf", "csv", "xlsx"]
    )

    if uploaded_file:
        st.success(f"Uploaded: {uploaded_file.name}")
    else:
        st.markdown(
            """
            <div class="eih-note">
              PDF, CSV, and Excel uploads are ready for the next workflow layer. The storage hook can be connected later without changing this interface.
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("</section>", unsafe_allow_html=True)
