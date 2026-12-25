"""Retitle existing birthday uploads with searchable titles.

Dry run by default. Pass --apply to update titles. Each run changes at most --limit
videos because videos.update costs ~50 quota units per call and the default daily
YouTube quota is 10,000 units. The script is idempotent: updated titles no longer
match the old patterns, so re-running picks up the remaining videos.
"""

import argparse
import os
import re

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build


SCOPES = ["https://www.googleapis.com/auth/youtube.force-ssl"]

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


def get_client():
    creds = Credentials(
        token=None,
        refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YOUTUBE_CLIENT_ID"],
        client_secret=os.environ["YOUTUBE_CLIENT_SECRET"],
        scopes=SCOPES,
    )
    creds.refresh(Request())
    return build("youtube", "v3", credentials=creds)


def uploads_playlist_id(youtube):
    response = youtube.channels().list(part="contentDetails", mine=True).execute()
    return response["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]


def iter_uploads(youtube, playlist_id):
    page_token = None
    while True:
        response = youtube.playlistItems().list(
            part="snippet",
            playlistId=playlist_id,
            maxResults=50,
            pageToken=page_token,
        ).execute()
        for item in response.get("items", []):
            yield item["snippet"]["resourceId"]["videoId"], item["snippet"]["title"]
        page_token = response.get("nextPageToken")
        if not page_token:
            return


def new_title(title):
    for pattern, build_title in RULES:
        match = pattern.match(title)
        if match:
            return build_title(match.group(1).strip())[:100]
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="Update titles (default is a dry run).")
    parser.add_argument("--limit", type=int, default=150, help="Maximum videos to update this run.")
    args = parser.parse_args()

    youtube = get_client()
    pending, unmatched = [], []
    for video_id, title in iter_uploads(youtube, uploads_playlist_id(youtube)):
        updated = new_title(title)
        if updated is None:
            if not title.startswith(("1 Hour", "Birthday Wish for", "Happy Birthday Song for")):
                unmatched.append((video_id, title))
        elif updated != title:
            pending.append((video_id, title, updated))

    print(f"{len(pending)} titles to change, {len(unmatched)} not matched by any rule.")
    for video_id, old, new in pending[: args.limit]:
        print(f"{video_id}: {old!r} -> {new!r}")
    for video_id, title in unmatched:
        print(f"UNMATCHED {video_id}: {title!r}")

    if not args.apply:
        print("Dry run: nothing changed. Re-run with --apply to update.")
        return

    for video_id, _old, new in pending[: args.limit]:
        snippet = youtube.videos().list(part="snippet", id=video_id).execute()["items"][0]["snippet"]
        snippet["title"] = new
        youtube.videos().update(part="snippet", body={"id": video_id, "snippet": snippet}).execute()
        print(f"updated {video_id}")


if __name__ == "__main__":
    main()
