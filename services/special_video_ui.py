# services/special_video_ui.py

import asyncio
import uuid

import streamlit as st

from services.audio_service import generate_audio
from services.special_video_service import (
    RELATIONSHIPS,
    name_wish_plan,
    relationship_plan,
    render_special_video,
)
from services.youtube_service import create_thumbnail, upload_video


MAX_MESSAGE_LENGTH = 80


def _create_and_upload(name, slides, title, description):
    gid = uuid.uuid4().hex[:8]
    thumb_path = f"generated/special_thumb_{gid}.jpg"
    audio_file = f"generated/special_audio_{gid}.mp3"

    with st.status("Creating video...", expanded=True) as status:
        st.write("Generating music...")
        asyncio.run(generate_audio("", audio_file))
        st.write("Rendering slides and overlays...")
        video_path, chapters, warnings = render_special_video(slides, name, audio_file)
        for warning in warnings:
            st.warning(f"Overlay skipped: {warning}")
        create_thumbnail(name, output_path=thumb_path)
        status.update(label="Video ready", state="complete")

    with st.status("Uploading to YouTube...", expanded=True) as status:
        link = upload_video(
            video_path,
            title,
            description,
            name=name,
            thumbnail_path=thumb_path,
            chapters=chapters,
            video_title=title,
            video_description=description,
        )
        status.update(label="Uploaded", state="complete")

    st.success(f"Uploaded: {link}")
    st.video(video_path)


def render_name_wish_tab():
    st.markdown("### 🌟 Birthday Wish for a Name")
    st.caption("Admin only. Creates a name-focused birthday wish video and uploads it to the channel.")

    name = st.text_input("Name", key="wish_name").strip()
    message = st.text_input(
        "Personal message",
        value="May all your dreams come true this year!",
        max_chars=MAX_MESSAGE_LENGTH,
        key="wish_message",
    ).strip()

    if st.button("🎬 Create & Upload Birthday Wish", type="primary", use_container_width=True, key="wish_go"):
        if not name:
            st.error("Enter a name.")
            return
        slides, title, description = name_wish_plan(name, message)
        _create_and_upload(name, slides, title, description)


def render_relationship_tab():
    st.markdown("### 💝 Birthday Song for a Relationship")
    st.caption("Admin only. Creates a birthday song for a family member or friend and uploads it to the channel.")

    col1, col2 = st.columns(2)
    with col1:
        name = st.text_input("Name", key="rel_name").strip()
    with col2:
        relation = st.selectbox("Relationship", RELATIONSHIPS, key="rel_relation")
    message = st.text_input(
        "Personal message",
        value="Thank you for everything you do. Have a wonderful birthday!",
        max_chars=MAX_MESSAGE_LENGTH,
        key="rel_message",
    ).strip()

    if st.button("🎬 Create & Upload Relationship Song", type="primary", use_container_width=True, key="rel_go"):
        if not name:
            st.error("Enter a name.")
            return
        slides, title, description = relationship_plan(name, relation, message)
        _create_and_upload(name, slides, title, description)
