# services/retitle_service.py

import re

import streamlit as st

from services.youtube_service import get_youtube_service


RULES = [
    (
        re.compile(r"^Happy Birthday (.+?)! Elegant Birthday Video \| 4K$"),
        lambda n: f"Happy Birthday {n} Song | Birthday Wish for {n} | Personalized Birthday Video",
    ),
    (
        re.compile(r"^Happy Birthday (.+?) 🎂 (?:Birthday Surprise )?#Shorts$"),
        lambda n: f"Happy Birthday {n} Song 🎂 Birthday Wish #Shorts",
    ),
]

SKIP_PREFIXES = ("1 Hour", "Birthday Wish for", "Happy Birthday Song for")


def new_title(title):
    for pattern, build_title in RULES:
        match = pattern.match(title)
        if match:
            return build_title(match.group(1).strip())[:100]
    return None


def _iter_uploads(youtube):
    playlist_id = youtube.channels().list(part="contentDetails", mine=True).execute()[
        "items"
    ][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    page_token = None
    while True:
        response = youtube.playlistItems().list(
            part="snippet", playlistId=playlist_id, maxResults=50, pageToken=page_token
        ).execute()
        for item in response.get("items", []):
            yield item["snippet"]["resourceId"]["videoId"], item["snippet"]["title"]
        page_token = response.get("nextPageToken")
        if not page_token:
            return


def plan_retitles(youtube):
    """Return (pending, unmatched). pending holds (video_id, old_title, new_title)."""
    pending, unmatched = [], []
    for video_id, title in _iter_uploads(youtube):
        updated = new_title(title)
        if updated is None:
            if not title.startswith(SKIP_PREFIXES):
                unmatched.append((video_id, title))
        elif updated != title:
            pending.append((video_id, title, updated))
    return pending, unmatched


def apply_retitles(youtube, pending):
    updated = 0
    for video_id, _old, new in pending:
        snippet = youtube.videos().list(part="snippet", id=video_id).execute()["items"][0]["snippet"]
        snippet["title"] = new
        youtube.videos().update(part="snippet", body={"id": video_id, "snippet": snippet}).execute()
        updated += 1
    return updated


def render_retitle_panel():
    with st.expander("🏷️ Retitle existing videos (admin)"):
        st.caption(
            "Rewrites old titles on existing uploads to searchable titles. "
            "Each update costs about 50 YouTube quota units, so use the limit to stay under the daily quota."
        )
        limit = st.number_input("Max updates this run", min_value=1, max_value=300, value=150, key="retitle_limit")

        if st.button("Preview title changes", key="retitle_preview"):
            with st.spinner("Reading channel uploads..."):
                pending, unmatched = plan_retitles(get_youtube_service())
            st.session_state.retitle_pending = pending[: int(limit)]
            st.session_state.retitle_total = len(pending)
            st.session_state.retitle_unmatched = unmatched

        pending = st.session_state.get("retitle_pending")
        if pending is None:
            return

        st.write(f"{st.session_state.retitle_total} titles need changes. Showing the first {len(pending)}.")
        for video_id, old, new in pending:
            st.write(f"`{video_id}`: {old}  →  **{new}**")
        for video_id, title in st.session_state.retitle_unmatched:
            st.caption(f"Not matched by any rule (left unchanged): `{video_id}` {title}")

        if pending and st.button("Apply title changes", type="primary", key="retitle_apply"):
            with st.spinner("Updating titles..."):
                count = apply_retitles(get_youtube_service(), pending)
            st.success(f"Updated {count} titles. Preview again to continue with the rest.")
            st.session_state.retitle_pending = None
