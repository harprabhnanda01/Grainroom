"""Grainroom photo library and editing workspace."""

import os
from html import escape

import streamlit as st
from PIL import Image

from grainroom.catalog.captions import analyze_image
from grainroom.catalog.library import StorageManager
from grainroom.catalog.search import SearchEngine
from grainroom.editing.editor import EditEngine
from grainroom.editing.instructions import synthesize_prompt_with_llm
from grainroom.editing.presets import PRESET_EDITS
from grainroom.settings import BASE_DIR
from grainroom.settings import GEMINI_API_KEY as DEFAULT_GEMINI_KEY
from grainroom.settings import OPENAI_API_BASE as DEFAULT_OPENAI_BASE
from grainroom.settings import OPENAI_API_KEY as DEFAULT_OPENAI_KEY
from seed_sample_data import seed_library

st.set_page_config(
    page_title="Grainroom | Photo workspace",
    page_icon=":material/camera:",
    layout="wide",
    initial_sidebar_state="expanded",
)

css_path = BASE_DIR / "assets" / "style.css"
if css_path.exists():
    with open(css_path, "r", encoding="utf-8") as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

if "storage" not in st.session_state:
    st.session_state.storage = StorageManager()
if "edit_engine" not in st.session_state:
    st.session_state.edit_engine = EditEngine()
if "search_engine" not in st.session_state:
    st.session_state.search_engine = SearchEngine()
if "selected_image_id" not in st.session_state:
    st.session_state.selected_image_id = None
if "openai_api_key" not in st.session_state:
    st.session_state.openai_api_key = DEFAULT_OPENAI_KEY
if "openai_api_base" not in st.session_state:
    st.session_state.openai_api_base = DEFAULT_OPENAI_BASE
if "gemini_api_key" not in st.session_state:
    st.session_state.gemini_api_key = DEFAULT_GEMINI_KEY
if "engine_mode" not in st.session_state:
    st.session_state.engine_mode = "openai" if DEFAULT_OPENAI_KEY else "local"
if "last_engineered_prompt" not in st.session_state:
    st.session_state.last_engineered_prompt = None

storage: StorageManager = st.session_state.storage
edit_engine: EditEngine = st.session_state.edit_engine
search_engine: SearchEngine = st.session_state.search_engine


def open_photo(image_id):
    st.session_state.selected_image_id = image_id
    st.session_state.page = "Editor"


def set_search(query):
    st.session_state.query = query


@st.dialog("Replace the entire collection?")
def reset_library():
    st.warning("This permanently removes all photos and edits in Grainroom and loads four samples.")
    if st.button("Replace with samples", type="primary"):
        seed_library()
        st.session_state.selected_image_id = None
        set_search("")
        st.rerun()


@st.dialog("Delete photo?")
def confirm_delete(image_id, title):
    st.write(f"Delete {title} and all its versions? This cannot be undone.")
    if st.button("Delete permanently", type="primary"):
        storage.delete_image(image_id)
        if st.session_state.selected_image_id == image_id:
            st.session_state.selected_image_id = None
        st.rerun()


all_images = storage.get_all_images()
total_versions = sum(len(img["versions"]) for img in all_images)
st.session_state.setdefault("page", "Collection")
with st.sidebar:
    st.markdown('<div class="wordmark"><i></i>Grainroom</div>', unsafe_allow_html=True)
    st.caption("WORKSPACE")
    for name, icon in [
        ("Collection", "grid_view"),
        ("Editor", "tune"),
        ("History", "history"),
        ("Prompt lab", "science"),
    ]:
        if st.button(
            name,
            icon=f":material/{icon}:",
            key=f"nav_{icon}",
            type="primary" if name == st.session_state.page else "secondary",
            use_container_width=True,
        ):
            if name != st.session_state.page:
                st.session_state.page = name
                st.rerun()
    st.divider()
    st.caption("PROCESSING")
    connections = st.expander("API connections")
with connections:
    is_azure = bool(
        st.session_state.openai_api_base and "azure" in st.session_state.openai_api_base.lower()
    )
    key_label = "Azure OpenAI API Key" if is_azure else "OpenAI API Key"

    user_openai_key = st.text_input(
        key_label,
        value=st.session_state.openai_api_key,
        type="password",
        help="Used for captions, prompts and image generation.",
    )
    if user_openai_key != st.session_state.openai_api_key:
        st.session_state.openai_api_key = user_openai_key

    with st.expander("Custom endpoint or Azure URL", expanded=is_azure):
        user_endpoint = st.text_input(
            "API Base URL",
            value=st.session_state.openai_api_base,
            help="Azure AI Foundry endpoint (e.g. .../openai/v1) or custom base URL",
        )
        if user_endpoint != st.session_state.openai_api_base:
            st.session_state.openai_api_base = user_endpoint
            os.environ["OPENAI_API_BASE"] = user_endpoint

    user_gemini_key = st.text_input(
        "Google Gemini API Key",
        value=st.session_state.gemini_api_key,
        type="password",
        help="Used for captions and prompts. Images are rendered locally.",
    )
    if user_gemini_key != st.session_state.gemini_api_key:
        st.session_state.gemini_api_key = user_gemini_key

with st.sidebar:
    engines = {"local": "Local filters"}
    if st.session_state.openai_api_key:
        engines["openai"] = "Azure OpenAI" if is_azure else "OpenAI"
    if st.session_state.gemini_api_key:
        engines["gemini"] = "Google Gemini"
    current = st.session_state.engine_mode
    st.session_state.engine_mode = st.selectbox(
        "Processing engine",
        list(engines),
        format_func=engines.get,
        index=list(engines).index(current) if current in engines else 0,
        label_visibility="collapsed",
    )
    st.divider()
    st.caption(f"{len(all_images)} photos  ·  {total_versions} versions")
    if st.button("Reset library", icon=":material/restart_alt:", use_container_width=True):
        reset_library()

page = st.session_state.page
titles = {
    "Collection": "Photo collection",
    "Editor": "Photo editor",
    "History": "Version history",
    "Prompt lab": "Prompt lab",
}
st.title(titles[page])

if page == "Collection":
    search_col, clear_col, import_col = st.columns([6, 1, 1.6])
    with search_col:
        search_query = st.text_input(
            "Search photos",
            key="query",
            label_visibility="collapsed",
            placeholder="Search by subject, mood or light…",
            icon=":material/search:",
        )
    clear_col.button("Clear", on_click=set_search, args=("",), use_container_width=True)
    filters = [
        ("Coast", "beach"),
        ("Dogs", "dog"),
        ("Workspace", "coffee workspace"),
        ("Portraits", "portrait woman"),
        ("Sunset", "golden hour sunset"),
        ("Edited", "edited"),
    ]
    for col, (label, query) in zip(st.columns(6), filters):
        col.button(
            label,
            on_click=set_search,
            args=(query,),
            use_container_width=True,
            type="primary" if query == search_query else "secondary",
        )

    with import_col.popover("Import", icon=":material/add:", use_container_width=True):
        upload_col1, upload_col2 = st.columns([3, 2])
        with upload_col1:
            uploaded_file = st.file_uploader(
                "Choose an image (PNG, JPG, JPEG, WEBP)",
                type=["png", "jpg", "jpeg", "webp"],
                key="library_uploader",
            )
        with upload_col2:
            custom_title = st.text_input(
                "Custom Title (Optional)", placeholder="e.g. Sunset in Malibu"
            )
            auto_caption = st.checkbox("Generate a caption and tags", value=True)

        if uploaded_file is not None:
            if st.button("Add to collection", type="primary", use_container_width=True):
                with st.spinner("Adding photo…"):
                    pil_img = Image.open(uploaded_file)
                    caption_data = {}
                    if auto_caption:
                        caption_data = analyze_image(
                            pil_img,
                            provider=st.session_state.engine_mode,
                            openai_key=st.session_state.openai_api_key,
                            gemini_key=st.session_state.gemini_api_key,
                            filename=uploaded_file.name,
                            base_url=st.session_state.get("openai_api_base"),
                        )

                    new_record = storage.add_original_image(
                        pil_image=pil_img,
                        filename=uploaded_file.name,
                        title=custom_title or caption_data.get("title"),
                        caption=caption_data.get("caption"),
                        tags=caption_data.get("tags"),
                        objects=caption_data.get("objects"),
                        dominant_colors=caption_data.get("dominant_colors"),
                    )
                    st.success(f"Added '{new_record['title']}' to your library!")
                    open_photo(new_record["id"])
                    st.rerun()

    if search_query:
        search_results = search_engine.search(
            search_query, all_images, openai_key=st.session_state.openai_api_key
        )
    else:
        search_results = [(img, 1.0, []) for img in all_images]
    st.markdown(
        f'<div class="count">{len(search_results):02d} PHOTOS</div>', unsafe_allow_html=True
    )

    if not all_images:
        st.info("Import a photo or load the sample library to begin.")
    elif not search_results:
        st.info("No matches. Try another description or clear the search.")
    for i, (photo, score, reasons) in enumerate(search_results):
        if i % 3 == 0:
            row = st.columns(3, gap="medium")
        image_id = photo["id"]
        version = storage.get_active_version(photo)
        thumb = BASE_DIR / version["thumbnail_path"]
        title = photo.get("title") or "Untitled"
        with row[i % 3], st.container(key=f"photo_{image_id}"):
            preview = thumb if thumb.exists() else BASE_DIR / version["image_path"]
            if preview.exists():
                st.image(str(preview), use_container_width=True)
            match = f"  ·  {score:.0%} match" if search_query and score > 0.1 else ""
            st.markdown(f'<div class="photo-title">{escape(title)}</div>', unsafe_allow_html=True)
            st.caption(f"v{version['version_number']}  ·  {len(photo['versions'])} versions{match}")
            edit, details = st.columns([3, 2])
            edit.button(
                "Edit",
                key=f"edit_btn_{image_id}",
                icon=":material/tune:",
                on_click=open_photo,
                args=(image_id,),
                use_container_width=True,
            )
            with details.popover("Details", use_container_width=True):
                st.write(title)
                st.write(photo.get("caption") or "No caption")
                st.caption(" · ".join(photo.get("tags", [])))
                if reasons:
                    st.write("Matched on " + ", ".join(reasons))
                if st.button("Delete photo", key=f"del_btn_{image_id}", icon=":material/delete:"):
                    confirm_delete(image_id, title)

elif page == "Editor":
    if not all_images:
        st.warning(
            "Your image library is empty. Please upload an image or click 'Reset library' in the sidebar."
        )
    else:
        img_options = {
            img["id"]: f"{img['title']} (v{storage.get_active_version(img)['version_number']})"
            for img in all_images
        }
        default_index = 0
        if st.session_state.selected_image_id in img_options:
            default_index = list(img_options.keys()).index(st.session_state.selected_image_id)

        selected_id = st.selectbox(
            "Choose a photo",
            options=list(img_options.keys()),
            format_func=lambda x: img_options[x],
            index=default_index,
        )
        st.session_state.selected_image_id = selected_id
        active_img_record = storage.get_image(selected_id)

        if active_img_record:
            active_version = storage.get_active_version(active_img_record)
            original_version = active_img_record["versions"][0]

            active_img_path = BASE_DIR / active_version["image_path"]
            orig_img_path = BASE_DIR / original_version["image_path"]

            st.caption(
                f"Version {active_version['version_number']}  /  {active_img_record['width']} × {active_img_record['height']} px  /  {active_img_record['created_at'][:10]}"
            )

            col_canvas, col_controls = st.columns([7, 5])

            with col_canvas:
                canvas_view_mode = st.radio(
                    "Canvas Display Mode",
                    ["Active Version", "Before & After (Original vs Active)"],
                    horizontal=True,
                    label_visibility="collapsed",
                )

                if canvas_view_mode == "Active Version":
                    if active_img_path.exists():
                        st.image(
                            str(active_img_path),
                            use_container_width=True,
                            caption=f"Preview v{active_version['version_number']} — {active_version.get('prompt', '')}",
                        )
                else:
                    col_before, col_after = st.columns(2)
                    with col_before:
                        st.markdown(
                            "<div style='text-align:center; font-weight:700; color:#635e54; font-size:0.85rem; margin-bottom:6px;'>ORIGINAL ASSET (v0)</div>",
                            unsafe_allow_html=True,
                        )
                        if orig_img_path.exists():
                            st.image(str(orig_img_path), use_container_width=True)
                    with col_after:
                        st.markdown(
                            f"<div style='text-align:center; font-weight:700; color:#a33b1c; font-size:0.85rem; margin-bottom:6px;'>ACTIVE REVISION (v{active_version['version_number']})</div>",
                            unsafe_allow_html=True,
                        )
                        if active_img_path.exists():
                            st.image(str(active_img_path), use_container_width=True)

                with st.expander("Scene details", expanded=False):
                    st.markdown(f"**Caption** {active_img_record.get('caption', 'N/A')}")

                    obj_c, col_c = st.columns(2)
                    with obj_c:
                        st.markdown("**Objects**")
                        for obj in active_img_record.get("objects", []):
                            st.markdown(f"- `{obj}`")
                    with col_c:
                        st.markdown("**Colours**")
                        for col in active_img_record.get("dominant_colors", []):
                            st.markdown(f"- `{col}`")

                    if active_img_record.get("tags"):
                        st.markdown("**Tags**")
                        st.markdown(
                            " ".join(
                                [
                                    f"<span class='badge-tag'>#{escape(t)}</span>"
                                    for t in active_img_record["tags"]
                                ]
                            ),
                            unsafe_allow_html=True,
                        )

                if active_img_path.exists():
                    with open(active_img_path, "rb") as f_img:
                        st.download_button(
                            label=f"Download Active Image (v{active_version['version_number']})",
                            data=f_img.read(),
                            file_name=f"{active_img_record['id']}_v{active_version['version_number']}.jpg",
                            mime="image/jpeg",
                            use_container_width=True,
                        )

            with col_controls:
                st.subheader("Quick looks")
                preset_keys = list(PRESET_EDITS.keys())

                p_col1, p_col2 = st.columns(2)
                for idx, p_key in enumerate(preset_keys):
                    p_info = PRESET_EDITS[p_key]
                    target_col = p_col1 if idx % 2 == 0 else p_col2
                    with target_col:
                        if st.button(
                            p_info["label"],
                            key=f"preset_btn_{p_key}",
                            use_container_width=True,
                            help=p_info["description"],
                        ):
                            with st.spinner(f"Applying '{p_info['label']}'..."):
                                with Image.open(active_img_path) as current_pil:
                                    edited_pil, eng_prompt, model_name = edit_engine.apply_preset(
                                        current_pil,
                                        p_key,
                                        engine_mode=st.session_state.engine_mode,
                                        openai_key=st.session_state.openai_api_key,
                                        gemini_key=st.session_state.gemini_api_key,
                                    )
                                    storage.add_version(
                                        image_id=active_img_record["id"],
                                        edited_image=edited_pil,
                                        prompt=p_info["label"],
                                        edit_type="preset",
                                        model_used=model_name,
                                        notes=f"Preset {p_info['label']}: {eng_prompt[:80]}",
                                    )
                                    st.session_state.last_engineered_prompt = eng_prompt
                                    st.success(f"Generated new version with {p_info['label']}!")
                                    st.rerun()

                st.markdown("---")

                st.markdown("### Custom edit")
                st.caption("Describe what you want to change.")

                st.markdown(
                    "<span style='font-size:0.75rem; color:#635e54;'>Try an example</span>",
                    unsafe_allow_html=True,
                )
                sug_c1, sug_c2 = st.columns(2)
                with sug_c1:
                    if st.button("Remove background", use_container_width=True):
                        st.session_state.custom_prompt_input = (
                            "remove the background and isolate subject on studio backdrop"
                        )
                    if st.button("Add trees", use_container_width=True):
                        st.session_state.custom_prompt_input = (
                            "add lush green autumn trees in the background"
                        )
                with sug_c2:
                    if st.button("Sunset lighting", use_container_width=True):
                        st.session_state.custom_prompt_input = (
                            "change colors and lighting to warm cinematic sunset golden hour"
                        )
                    if st.button("Neon glow", use_container_width=True):
                        st.session_state.custom_prompt_input = "apply cyberpunk neon lighting with electric cyan and magenta reflections"

                user_instruction = st.text_area(
                    "Edit Prompt",
                    value=st.session_state.get("custom_prompt_input", ""),
                    placeholder="e.g. 'remove the person on the left', 'make it look like vintage 1970s film', 'add dramatic storm clouds'...",
                    height=100,
                    label_visibility="collapsed",
                )

                if st.button("Apply edit", type="primary", use_container_width=True):
                    if not user_instruction.strip():
                        st.error("Please enter a natural language instruction.")
                    else:
                        with st.spinner("Creating a new version…"):
                            with Image.open(active_img_path) as current_pil:
                                edit_result = edit_engine.apply_custom_instruction(
                                    image=current_pil,
                                    instruction=user_instruction,
                                    image_caption=active_img_record.get("caption", ""),
                                    objects_list=active_img_record.get("objects", []),
                                    engine_mode=st.session_state.engine_mode,
                                    openai_key=st.session_state.openai_api_key,
                                    gemini_key=st.session_state.gemini_api_key,
                                )

                                storage.add_version(
                                    image_id=active_img_record["id"],
                                    edited_image=edit_result["edited_image"],
                                    prompt=user_instruction,
                                    edit_type="custom_prompt",
                                    model_used=edit_result["model_used"],
                                    notes=f"Category: {edit_result['edit_category']}",
                                )
                                st.session_state.last_engineered_prompt = edit_result[
                                    "engineered_prompt"
                                ]
                                st.success(
                                    "Edit successfully applied and registered as a new version!"
                                )
                                st.rerun()

                if st.session_state.last_engineered_prompt:
                    with st.expander("Last generated prompt", expanded=True):
                        st.write(st.session_state.last_engineered_prompt)


elif page == "History":
    all_images = storage.get_all_images()
    if not all_images:
        st.info("Your collection is empty.")
    else:
        img_opts = {img["id"]: img["title"] for img in all_images}
        chosen_id = st.selectbox(
            "Choose a photo",
            options=list(img_opts.keys()),
            format_func=lambda x: img_opts[x],
            index=list(img_opts.keys()).index(st.session_state.selected_image_id)
            if st.session_state.selected_image_id in img_opts
            else 0,
        )
        img_record = storage.get_image(chosen_id)

        if img_record:
            st.markdown(f"### *{img_record['title']}*")
            st.caption("Restore any version without losing later edits.")

            for ver in reversed(img_record["versions"]):
                ver_id = ver["version_id"]
                is_active = ver_id == img_record.get("current_version_id")
                v_num = ver.get("version_number", 0)

                with st.container(border=True):
                    col_thumb, col_meta, col_actions = st.columns([2, 5, 2])

                    with col_thumb:
                        thumb_file = BASE_DIR / ver["thumbnail_path"]
                        if thumb_file.exists():
                            st.image(str(thumb_file), use_container_width=True)
                        else:
                            full_file = BASE_DIR / ver["image_path"]
                            if full_file.exists():
                                st.image(str(full_file), use_container_width=True)

                    with col_meta:
                        st.subheader(f"Version {v_num}" + ("  ·  Current" if is_active else ""))
                        st.write(ver.get("prompt") or "Original photo")
                        st.caption(
                            f"{ver.get('timestamp')}  ·  {ver.get('edit_type')}  ·  {ver.get('model_used')}"
                        )

                    with col_actions:
                        st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)
                        if not is_active:
                            if st.button(
                                "Restore", key=f"revert_btn_{ver_id}", use_container_width=True
                            ):
                                storage.revert_to_version(img_record["id"], ver_id)
                                st.success(f"Reverted to Version {v_num}!")
                                st.rerun()

                        img_full_path = BASE_DIR / ver["image_path"]
                        if img_full_path.exists():
                            with open(img_full_path, "rb") as f_dl:
                                st.download_button(
                                    label="Download",
                                    data=f_dl.read(),
                                    file_name=f"{img_record['id']}_v{v_num}.jpg",
                                    mime="image/jpeg",
                                    key=f"dl_ver_{ver_id}",
                                    use_container_width=True,
                                )


elif page == "Prompt lab":
    st.write(
        "Try an instruction with a scene description. This preview leaves your photos unchanged."
    )
    with st.expander("How edits work"):
        st.markdown("""
        1. On import, optional vision analysis describes subjects, colours and lighting.
        2. The prompt builder combines that context with your instruction and specifies what to preserve.
        3. In the editor, the selected engine renders a new version. History keeps earlier versions available.
        """)
    test_c1, test_c2 = st.columns(2)
    with test_c1:
        test_context = st.text_area(
            "Scene description",
            value="A smiling young woman in an autumn park with soft golden hour backlighting, trees, and bokeh.",
            height=100,
        )
    with test_c2:
        test_raw_instruction = st.text_input(
            "Edit instruction",
            value="add a retro bicycle leaning on a park bench in the background",
        )
        if st.button("Preview prompt", use_container_width=True):
            with st.spinner("Preparing prompt…"):
                synth_result = synthesize_prompt_with_llm(
                    user_instruction=test_raw_instruction,
                    image_caption=test_context,
                    openai_key=st.session_state.openai_api_key,
                    gemini_key=st.session_state.gemini_api_key,
                )
                st.session_state.synth_demo = synth_result

    if "synth_demo" in st.session_state:
        res = st.session_state.synth_demo
        st.subheader("Generated prompt")
        st.caption(res.get("edit_category", ""))
        st.write(res.get("summary_of_changes", ""))
        st.info(res.get("engineered_prompt", ""))
        st.write("**Avoid**", res.get("negative_prompt") or "None")
