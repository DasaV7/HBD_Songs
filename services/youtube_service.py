# services/youtube_service.py

import streamlit as st
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from googleapiclient.errors import HttpError
from PIL import Image, ImageDraw, ImageFont
import os
import random
import re
import uuid


FULL_VIDEO_PLAYLISTS = (
    "Elegant Birthday Screensavers",
    "Happy Birthday Videos 2026",
)
SHORTS_PLAYLIST = "Shorts_List"


# SCOPES = [
#     "https://www.googleapis.com/auth/youtube.upload",
#     "https://www.googleapis.com/auth/youtube",
#     "https://www.googleapis.com/auth/youtube.force-ssl"
# ]
SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",
    "https://www.googleapis.com/auth/youtube.force-ssl"
]


def get_youtube_service():
    client_id = os.getenv("YOUTUBE_CLIENT_ID") or st.secrets["YOUTUBE_CLIENT_ID"]
    client_secret = os.getenv("YOUTUBE_CLIENT_SECRET") or st.secrets["YOUTUBE_CLIENT_SECRET"]
    refresh_token = os.getenv("YOUTUBE_REFRESH_TOKEN") or st.secrets["YOUTUBE_REFRESH_TOKEN"]

    creds = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
        scopes=SCOPES,
    )

    if not creds.valid:
        creds.refresh(Request())

    return build("youtube", "v3", credentials=creds)

def create_thumbnail(name: str, output_path: str = "generated/thumbnail.jpg"):
    """Create a randomly themed pastel birthday thumbnail."""
    width, height = 1280, 720
    palettes = [
        ((255, 215, 226), (203, 220, 255), (255, 241, 220)),
        ((218, 241, 233), (203, 224, 255), (255, 233, 239)),
        ((255, 231, 205), (255, 211, 226), (233, 224, 255)),
        ((224, 231, 255), (220, 246, 239), (255, 239, 211)),
        ((255, 225, 233), (238, 224, 255), (215, 241, 247)),
        ((255, 238, 205), (220, 237, 255), (231, 220, 255)),
    ]
    start_color, end_color, accent_color = random.choice(palettes)
    horizontal_gradient = random.choice([True, False])
    img = Image.new("RGB", (width, height))
    draw = ImageDraw.Draw(img)
    steps = width if horizontal_gradient else height
    for step in range(steps):
        ratio = step / max(steps - 1, 1)
        color = tuple(
            round(start * (1 - ratio) + end * ratio)
            for start, end in zip(start_color, end_color)
        )
        if horizontal_gradient:
            draw.line((step, 0, step, height), fill=color)
        else:
            draw.line((0, step, width, step), fill=color)

    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    overlay_draw = ImageDraw.Draw(overlay)
    for _ in range(16):
        x = random.randint(-60, width + 60)
        y = random.randint(-60, height + 60)
        radius = random.randint(35, 115)
        overlay_draw.ellipse(
            (x - radius, y - radius, x + radius, y + radius),
            fill=(*accent_color, random.randint(24, 58)),
        )
    img = Image.alpha_composite(img.convert("RGBA"), overlay)
    draw = ImageDraw.Draw(img)

    draw.rounded_rectangle(
        (68, 82, 1212, 600),
        radius=48,
        fill=random.choice([
            (255, 255, 255, 184),
            (255, 250, 253, 192),
            (247, 250, 255, 188),
        ]),
        outline=(255, 255, 255, 232),
        width=4,
    )

    def load_font(size):
        for path in (
            "assets/fonts/Poppins-SemiBold.ttf",
            "assets/fonts/Montserrat-SemiBold.ttf",
            "assets/fonts/Poppins-Bold.ttf",
        ):
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
        return ImageFont.load_default()

    def text_width(text, font):
        bbox = draw.textbbox((0, 0), text, font=font)
        return bbox[2] - bbox[0]

    title = "Happy Birthday"
    title_font = load_font(82)
    while text_width(title, title_font) > 1020 and getattr(title_font, "size", 0) > 48:
        title_font = load_font(title_font.size - 4)
    name_text = f"{name}!"
    name_font = load_font(112)
    while text_width(name_text, name_font) > 1020 and getattr(name_font, "size", 0) > 42:
        name_font = load_font(name_font.size - 4)

    name_width = text_width(name_text, name_font)
    title_y, name_y = 192, 318
    text_color = random.choice(["#514767", "#4A5C70", "#694D69", "#465F5C"])
    draw.text(
        ((width - text_width(title, title_font)) // 2, title_y),
        title,
        font=title_font,
        fill=text_color,
    )
    draw.text(
        ((width - name_width) // 2, name_y),
        name_text,
        font=name_font,
        fill=text_color,
    )

    confetti_colors = ["#F49BB7", "#F5C977", "#91CFC3", "#9EAFE8", "#D0A7DB"]
    for _ in range(38):
        x = random.randint(90, width - 90)
        y = random.choice([random.randint(105, 165), random.randint(525, 580)])
        size = random.randint(5, 12)
        color = random.choice(confetti_colors)
        if random.choice([True, False]):
            draw.ellipse((x, y, x + size, y + size), fill=color)
        else:
            draw.rounded_rectangle(
                (x, y, x + size * 2, y + size),
                radius=size // 2,
                fill=color,
            )

    try:
        emoji_font = ImageFont.truetype("assets/fonts/NotoColorEmoji.ttf", 76)
        draw.text((126, 238), "🎂", font=emoji_font, embedded_color=True)
        draw.text((1050, 238), "🎈", font=emoji_font, embedded_color=True)
    except (OSError, TypeError, ValueError):
        draw.ellipse((142, 240, 218, 328), fill="#F49BB7")
        draw.line((180, 328, 180, 370), fill="#A987A4", width=3)
        draw.ellipse((1052, 240, 1128, 328), fill="#91CFC3")
        draw.line((1090, 328, 1090, 370), fill="#A987A4", width=3)

    draw.rounded_rectangle(
        (315, 612, 965, 668),
        radius=28,
        fill=(255, 255, 255, 220),
        outline=(255, 255, 255, 245),
        width=2,
    )
    banner_font = load_font(30)
    banner = "A little celebration, made just for you"
    draw.text(
        ((width - text_width(banner, banner_font)) // 2, 624),
        banner,
        font=banner_font,
        fill=text_color,
    )

    try:
        font_web = ImageFont.truetype("assets/fonts/Poppins-Regular.ttf", 22)
    except OSError:
        font_web = load_font(22)
    website = "hbdsongs.streamlit.app"
    draw.text(
        ((width - text_width(website, font_web)) // 2, 684),
        website,
        font=font_web,
        fill=text_color,
    )

    os.makedirs(os.path.dirname(output_path) or "generated", exist_ok=True)
    img.convert("RGB").save(output_path, quality=95)
    return output_path
    
def get_or_create_playlist(youtube, title: str, description: str = ""):
    """Get existing playlist or create new one"""
    playlist_id = find_playlist_id(youtube, title)
    if playlist_id:
        return playlist_id

    # Create new playlist
    body = {
        "snippet": {
            "title": title,
            "description": description
        },
        "status": {
            "privacyStatus": "public"
        }
    }
    response = youtube.playlists().insert(part="snippet,status", body=body).execute()
    return response["id"]


def find_playlist_id(youtube, title: str):
    """Find an existing owned playlist by its exact title."""
    page_token = None
    while True:
        request = youtube.playlists().list(
            part="snippet",
            mine=True,
            maxResults=50,
            pageToken=page_token,
        )
        response = request.execute()
        for item in response.get("items", []):
            if item.get("snippet", {}).get("title") == title:
                return item["id"]
        page_token = response.get("nextPageToken")
        if not page_token:
            return None


def add_video_to_playlist(youtube, playlist_id: str, video_id: str):
    body = {
        "snippet": {
            "playlistId": playlist_id,
            "resourceId": {
                "kind": "youtube#video",
                "videoId": video_id
            }
        }
    }
    youtube.playlistItems().insert(part="snippet", body=body).execute()


def format_timestamp(seconds: float) -> str:
    total = int(seconds)
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def post_name_prompt_comment(youtube, video_id: str, name: str):
    """Post a comment inviting viewers to name someone. The API cannot pin comments."""
    text = (
        "🎂 Drop the birthday person's name below! 👇\n"
        f"Want a video made for {name} or someone you love? "
        "https://hbdsongs.streamlit.app"
    )
    body = {
        "snippet": {
            "videoId": video_id,
            "topLevelComment": {"snippet": {"textOriginal": text}},
        }
    }
    youtube.commentThreads().insert(part="snippet", body=body).execute()


def upload_video(
    video_path: str,
    title: str,
    description: str = "",
    name: str = "",
    thumbnail_path: str | None = None,
    chapters: list | None = None,
    video_title: str | None = None,
    playlist_titles: tuple = FULL_VIDEO_PLAYLISTS,
    post_comment: bool = True,
    add_one_hour_note: bool = True,
    video_description: str | None = None,
) -> str:
    try:
        youtube = get_youtube_service()
        playlist_ids = []
        for playlist_title in playlist_titles:
            playlist_id = find_playlist_id(youtube, playlist_title)
            if not playlist_id:
                raise ValueError(f"YouTube playlist not found: {playlist_title}")
            playlist_ids.append((playlist_title, playlist_id))

        # Better title
        final_title = video_title or f"Happy Birthday {name} Song | Birthday Wish for {name} | Personalized Birthday Video"
        final_title = final_title[:100]

        # Description with website link
        final_description = f"""🎈 Happy Birthday {name}! 🎂

Celebrate in style with this elegant personalized Happy Birthday video created just for {name}.

✨ Perfect for:
• Birthday parties
• Home celebrations
• TV displays & screensavers
• Family gatherings

This video was created with love using AI.

🔗 Request your own Custom Birthday Video here:
https://hbdsongs.streamlit.app

If you enjoy this video, please Like, Share and Subscribe for more birthday videos!

Thank you for watching and Happy Birthday {name}! 

#HappyBirthday #HappyBirthday{name.replace(" ", "")} #BirthdayVideo #BirthdayWishes #BirthdayScreensaver #4KBirthday #PartyDecor #BirthdayBackground
"""

        final_description = video_description or final_description
        extras = ""
        if chapters:
            extras += "\n\n⏱ Chapters\n" + "\n".join(
                f"{format_timestamp(start)} {label}" for start, label in chapters
            )
        if playlist_ids:
            extras += "\n\n▶ Watch more birthday videos:\n" + "\n".join(
                f"https://www.youtube.com/playlist?list={playlist_id}"
                for _, playlist_id in playlist_ids
            )
        if add_one_hour_note:
            extras += (
                "\n\n🎞️ Want a 1-hour version of this video?\n"
                "Comment on this video on YouTube and ask for it!"
            )
        final_description = final_description.rstrip() + extras

        body = {
            "snippet": {
                "title": final_title,
                "description": final_description,
                "tags": [
                    "Happy Birthday",
                    f"Happy Birthday {name}",
                    "Birthday Video",
                    "Birthday Wishes",
                    "Birthday Screensaver",
                    "4K Birthday",
                    "Party Decor",
                    "Elegant Birthday",
                    "Birthday Celebration"
                ],
                "categoryId": "22",
            },
            "status": {
                "privacyStatus": "public",
                "selfDeclaredMadeForKids": False,
            },
        }

        media = MediaFileUpload(
            video_path,
            mimetype="video/mp4",
            resumable=True,
            chunksize=5 * 1024 * 1024
        )

        request = youtube.videos().insert(
            part="snippet,status",
            body=body,
            media_body=media
        )

        response = None
        while response is None:
            status, response = request.next_chunk()
            if status:
                st.write(f"Upload progress: {int(status.progress() * 100)}%")

        video_id = response["id"]
        video_url = f"https://www.youtube.com/watch?v={video_id}"

        for playlist_title, playlist_id in playlist_ids:
            try:
                add_video_to_playlist(youtube, playlist_id, video_id)
            except Exception as e:
                raise RuntimeError(
                    f"Video uploaded ({video_url}) but could not be added to "
                    f"playlist '{playlist_title}': {e}"
                ) from e

        if post_comment:
            try:
                post_name_prompt_comment(youtube, video_id, name)
            except Exception as e:
                st.write(f"Comment skipped: {e}")

        # ===== Upload Thumbnail =====
        try:
            safe_name = re.sub(r"[^\w-]+", "_", name, flags=re.UNICODE).strip("_")
            thumb_path = thumbnail_path or (
                f"generated/{safe_name or 'birthday'}_{uuid.uuid4().hex[:8]}_thumbnail.jpg"
            )
            if not os.path.exists(thumb_path):
                thumb_path = create_thumbnail(name, output_path=thumb_path)

            youtube.thumbnails().set(
                videoId=video_id,
                media_body=MediaFileUpload(thumb_path)
            ).execute()
            st.write("Thumbnail uploaded")
        except Exception as e:
            st.write(f"Thumbnail skipped: {e}")

        return video_url

    except Exception as e:
        raise Exception(f"Upload failed: {str(e)}")

def upload_short(
    video_file,
    title,
    description,
    privacy_status="public"
):
    """
    Upload reel video to YouTube Shorts.
    """

    try:

        youtube = get_youtube_service()
        shorts_playlist_id = find_playlist_id(youtube, SHORTS_PLAYLIST)
        if not shorts_playlist_id:
            raise ValueError(f"YouTube playlist not found: {SHORTS_PLAYLIST}")

        body = {
            "snippet": {
                "title": title[:100],
                "description": description,
                "categoryId": "22",
                "tags": [
                    "Shorts",
                    "Happy Birthday",
                    "Birthday Video"
                ]
            },
            "status": {
                "privacyStatus": privacy_status,
                "selfDeclaredMadeForKids": False
            }
        }

        media = MediaFileUpload(
            video_file,
            mimetype="video/mp4",
            resumable=True
        )

        request = youtube.videos().insert(
            part="snippet,status",
            body=body,
            media_body=media
        )

        response = None

        while response is None:

            status, response = request.next_chunk()

            if status:
                st.write(
                    f"Shorts Upload Progress: "
                    f"{int(status.progress() * 100)}%"
                )

        video_id = response["id"]
        video_url = f"https://www.youtube.com/watch?v={video_id}"

        try:
            add_video_to_playlist(youtube, shorts_playlist_id, video_id)
        except Exception as e:
            raise RuntimeError(
                f"Short uploaded ({video_url}) but could not be added to "
                f"playlist '{SHORTS_PLAYLIST}': {e}"
            ) from e

        return (
            video_url
        )

    except Exception as e:

        raise Exception(
            f"Shorts upload failed: {e}"
        )
