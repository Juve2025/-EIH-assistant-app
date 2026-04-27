import streamlit as st

from backend_client import (
    BackendError,
    create_task,
    fetch_export_info,
    format_assistant_output,
    format_progress_output,
    get_download_name,
    get_mime_type,
    read_export_file,
    wait_for_result,
)


def render_report_generator():
    st.markdown(
        """
        <section class="eih-section">
          <div class="eih-section-head">
            <h2 class="eih-section-title">Report Generator</h2>
            <p class="eih-section-copy">Turn a plain-language brief into a research-backed deliverable with live progress and polished export options.</p>
          </div>
          <div class="eih-note">Describe the report scope clearly. Slide count, tone, audience, and export preferences all improve the outcome.</div>
        """,
        unsafe_allow_html=True,
    )

    if "report_prompt" not in st.session_state:
        st.session_state.report_prompt = ""
    if "report_task_id" not in st.session_state:
        st.session_state.report_task_id = None
    if "report_result_text" not in st.session_state:
        st.session_state.report_result_text = None
    if "report_export_files" not in st.session_state:
        st.session_state.report_export_files = {}
    if "report_progress_text" not in st.session_state:
        st.session_state.report_progress_text = None
    if "session_id" not in st.session_state:
        st.session_state.session_id = "streamlit-session"

    prompt = st.text_area(
        "Describe the report you want",
        value=st.session_state.report_prompt,
        placeholder="Example: Create an investment report for the East Africa logistics market.",
        height=140,
    )
    st.session_state.report_prompt = prompt

    if st.button("Generate Report", type="primary"):
        if not prompt.strip():
            st.warning("Enter a report request first.")
        else:
            progress_placeholder = st.empty()
            try:
                task_id = create_task(
                    st.session_state.backend_url,
                    f"report: {prompt}",
                    st.session_state.session_id,
                )
                st.session_state.report_task_id = task_id
                st.session_state.report_export_files = {}
                st.session_state.report_progress_text = None

                def update_progress(payload):
                    progress_text = format_progress_output(payload)
                    st.session_state.report_progress_text = progress_text
                    progress_placeholder.markdown(progress_text)

                result = wait_for_result(
                    st.session_state.backend_url,
                    task_id,
                    progress_callback=update_progress,
                )
                st.session_state.report_progress_text = None
                st.session_state.report_result_text = format_assistant_output(result)
                progress_placeholder.empty()
            except BackendError as exc:
                message = f"Backend error: {exc}"
                if st.session_state.report_progress_text:
                    message = f"{st.session_state.report_progress_text}\n\n{message}"
                progress_placeholder.error(message)
            except Exception as exc:
                progress_placeholder.error(f"Unexpected error: {exc}")

    if st.session_state.report_result_text:
        st.markdown(st.session_state.report_result_text)
    elif st.session_state.report_progress_text:
        st.markdown(st.session_state.report_progress_text)

    task_id = st.session_state.report_task_id
    if not task_id:
        return

    st.caption(f"Latest report task: `{task_id}`")
    cols = st.columns(3)
    export_types = [("pdf", "Save PDF"), ("word", "Save Word"), ("ppt", "Save PPT")]

    for col, (format_name, label) in zip(cols, export_types):
        with col:
            if st.button(label, key=f"report-export-{format_name}", use_container_width=True):
                try:
                    file_info = fetch_export_info(
                        st.session_state.backend_url,
                        task_id,
                        format_name,
                    )
                    if file_info:
                        st.session_state.report_export_files[format_name] = file_info
                    else:
                        st.warning(f"{format_name.upper()} export is not ready yet.")
                except BackendError as exc:
                    st.error(f"{format_name.upper()} export failed: {exc}")
                except Exception as exc:
                    st.error(f"{format_name.upper()} export error: {exc}")

    for format_name, file_info in st.session_state.report_export_files.items():
        try:
            file_path = file_info["file"]
            file_bytes = read_export_file(file_path)
            st.download_button(
                label=f"Download {format_name.upper()}",
                data=file_bytes,
                file_name=get_download_name(file_path, file_info.get("file_name")),
                mime=get_mime_type(format_name),
                key=f"report-download-{format_name}",
                use_container_width=True,
            )
            if file_info.get("source") == "manus":
                st.caption(f"{format_name.upper()} source: Manus original file")
            elif file_info.get("source") == "manus_generated":
                st.caption(f"{format_name.upper()} source: Manus generated export")
        except BackendError as exc:
            st.error(str(exc))

    st.markdown("</section>", unsafe_allow_html=True)
