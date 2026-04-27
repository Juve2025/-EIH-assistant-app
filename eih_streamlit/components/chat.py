import streamlit as st

from backend_client import (
    BackendError,
    create_task,
    fetch_export_info,
    format_assistant_output,
    format_progress_output,
    get_download_name,
    get_mime_type,
    get_result,
    read_export_file,
    wait_for_result,
)


def render_chat():
    st.markdown(
        """
        <section class="eih-section">
          <div class="eih-section-head">
            <h2 class="eih-section-title">AI Assistant</h2>
            <p class="eih-section-copy">Use the live workspace for research prompts, fast analysis, and export-ready outputs.</p>
          </div>
        """,
        unsafe_allow_html=True,
    )

    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "session_id" not in st.session_state:
        st.session_state.session_id = "streamlit-session"
    if "latest_task_id" not in st.session_state:
        st.session_state.latest_task_id = None
    if "latest_export_files" not in st.session_state:
        st.session_state.latest_export_files = {}
    if "latest_progress_text" not in st.session_state:
        st.session_state.latest_progress_text = None

    st.markdown(
        """
        <div class="eih-note">
          Ask for reports, investment analysis, or risk reviews. The assistant will surface live progress while Manus works in the background.
        </div>
        """,
        unsafe_allow_html=True,
    )

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    _render_export_actions()

    user_input = st.chat_input("Ask EIH AI...")
    if not user_input:
        st.markdown("</section>", unsafe_allow_html=True)
        return

    st.session_state.messages.append({"role": "user", "content": user_input})

    with st.chat_message("user"):
        st.markdown(user_input)

    with st.chat_message("assistant"):
        placeholder = st.empty()
        placeholder.markdown("Processing your request...")

        try:
            task_id = create_task(
                st.session_state.backend_url,
                user_input,
                st.session_state.session_id,
            )
            st.session_state.latest_task_id = task_id
            st.session_state.latest_export_files = {}
            st.session_state.latest_progress_text = None

            def update_progress(payload):
                progress_text = format_progress_output(payload)
                st.session_state.latest_progress_text = progress_text
                placeholder.markdown(progress_text)

            result = wait_for_result(
                st.session_state.backend_url,
                task_id,
                progress_callback=update_progress,
            )
            assistant_text = format_assistant_output(result)
            st.session_state.latest_progress_text = None
            placeholder.markdown(assistant_text)
            st.session_state.messages.append(
                {"role": "assistant", "content": assistant_text}
            )
        except BackendError as exc:
            if "Timed out waiting for the backend result" in str(exc):
                error_text = (
                    f"Task is still running. {exc} "
                    f"Use Refresh Result for task `{st.session_state.latest_task_id}`."
                )
            else:
                error_text = f"Backend error: {exc}"
            if st.session_state.latest_progress_text:
                error_text = f"{st.session_state.latest_progress_text}\n\n{error_text}"
            placeholder.error(error_text)
            st.session_state.messages.append(
                {"role": "assistant", "content": error_text}
            )
        except Exception as exc:
            error_text = f"Unexpected error: {exc}"
            placeholder.error(error_text)
            st.session_state.messages.append(
                {"role": "assistant", "content": error_text}
            )

    st.markdown("</section>", unsafe_allow_html=True)
    st.rerun()


def _render_export_actions():
    task_id = st.session_state.get("latest_task_id")
    if not task_id:
        return

    st.caption(f"Latest task: `{task_id}`")
    action_cols = st.columns(4)
    with action_cols[0]:
        if st.button("Refresh Result", use_container_width=True):
            try:
                payload = get_result(
                    st.session_state.backend_url,
                    task_id,
                    format_name="text",
                )
                status = (payload.get("status") or "").lower()
                if status == "completed":
                    assistant_text = format_assistant_output(payload)
                    st.session_state.latest_progress_text = None
                    st.session_state.messages.append(
                        {"role": "assistant", "content": assistant_text}
                    )
                    st.success("Latest result loaded.")
                    st.rerun()
                elif status == "failed":
                    st.error(payload.get("error", "Task failed."))
                else:
                    progress_text = format_progress_output(payload)
                    st.session_state.latest_progress_text = progress_text
                    st.info("Task still running. Progress updated below.")
                    st.markdown(progress_text)
            except BackendError as exc:
                st.error(f"Refresh failed: {exc}")
            except Exception as exc:
                st.error(f"Refresh error: {exc}")

    cols = action_cols[1:]
    export_types = [("pdf", "Export PDF"), ("word", "Export Word"), ("ppt", "Export PPT")]

    for col, (format_name, label) in zip(cols, export_types):
        with col:
            if st.button(label, use_container_width=True):
                try:
                    file_info = fetch_export_info(
                        st.session_state.backend_url,
                        task_id,
                        format_name,
                    )
                    if not file_info:
                        st.warning(f"{format_name.upper()} export is not ready yet.")
                    else:
                        st.session_state.latest_export_files[format_name] = file_info
                except BackendError as exc:
                    st.error(f"{format_name.upper()} export failed: {exc}")
                except Exception as exc:
                    st.error(f"{format_name.upper()} export error: {exc}")

    export_files = st.session_state.get("latest_export_files", {})
    for format_name, file_info in export_files.items():
        try:
            file_path = file_info["file"]
            file_bytes = read_export_file(file_path)
            st.download_button(
                label=f"Download {format_name.upper()}",
                data=file_bytes,
                file_name=get_download_name(file_path, file_info.get("file_name")),
                mime=get_mime_type(format_name),
                key=f"chat-download-{format_name}",
                use_container_width=True,
            )
            if file_info.get("source") == "manus":
                st.caption(f"{format_name.upper()} source: Manus original file")
            elif file_info.get("source") == "manus_generated":
                st.caption(f"{format_name.upper()} source: Manus generated export")
        except BackendError as exc:
            st.error(str(exc))
