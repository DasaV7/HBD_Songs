# services/special_video_service.py

import os
import random
import uuid

from moviepy.editor import (
    AudioFileClip,
    CompositeAudioClip,
    concatenate_audioclips,
    concatenate_videoclips,
)
from moviepy.audio.fx.all import audio_fadein, audio_fadeout

from services.video_service import (
    add_random_gif_overlay,
    build_sfx_clips,
    create_slide,
    get_media_files,
)


RELATIONSHIPS = [
    "Mom", "Dad", "Sister", "Brother", "Best Friend", "Wife",
    "Husband", "Grandma", "Grandpa", "Teacher", "Son", "Daughter",
]

END_TEXT = (
    "Thank You for Watching!\n"
    "Watch more birthday videos in our playlists:\n"
    "Elegant Birthday Screensavers\n"
    "Happy Birthday Videos 2026\n\n"
    "Custom video for your loved one?\n"
    "hbdsongs.streamlit.app"
)


def name_wish_plan(name: str, message: str):
    slides = [
        (f"Birthday Wish\nfor\n{name}", 10),
        (f"Happy Birthday\n{name}", 12),
        (f"This birthday song\nis made just for {name}", 12),
        (message, 12),
        ("Wishing you\nall the happiness", 12),
        (f"Cheers to you\n{name}", 12),
    ]
    title = f"Birthday Wish for {name} | Happy Birthday {name} Song | Personalized Birthday Video"
    description = (
        f"Happy Birthday {name}!\n\n"
        f"A personalized birthday wish song for {name}, created with a custom message.\n\n"
        "Want a video made for someone you love? Visit https://hbdsongs.streamlit.app\n\n"
        f"#HappyBirthday #BirthdayWish{name.replace(' ', '')} #HappyBirthdaySong #BirthdayWishes"
    )
    return slides, title[:100], description


def relationship_plan(name: str, relation: str, message: str):
    slides = [
        (f"Happy Birthday\nto my {relation}", 10),
        (f"For my {relation}\n{name}", 12),
        (message, 12),
        ("You mean the world\nto me", 12),
        ("Thank you for\nall your love", 12),
        (f"Happy Birthday\n{name}!", 12),
    ]
    title = f"Happy Birthday Song for My {relation} {name} | Birthday Wish for {relation}"
    description = (
        f"Happy Birthday to my {relation}, {name}!\n\n"
        f"A heartfelt birthday song for my {relation}, with a personal message.\n\n"
        "Make one for your own family or friends: https://hbdsongs.streamlit.app\n\n"
        f"#HappyBirthday #Birthday{relation.replace(' ', '')} #BirthdaySong #BirthdayWishes"
    )
    return slides, title[:100], description


def _chapters(slides, starts, section_duration):
    """YouTube chapters start at 0:00 and need at least 10s between entries."""
    def label(text):
        return " ".join(text.split())[:60]

    chapters = [(0.0, label(slides[1][0]))]
    chapters += [(starts[i], label(slides[i][0])) for i in range(2, len(slides))]
    chapters.append((section_duration, "Thank You for Watching"))
    return chapters


def render_special_video(slides, name: str, audio_file: str):
    """Render a slide sequence with overlays, sound effects, and a shared end card."""
    os.makedirs("generated", exist_ok=True)
    gid = uuid.uuid4().hex[:8]

    backgrounds = get_media_files("assets/backgrounds", (".jpg", ".jpeg", ".png"))
    if len(backgrounds) < 5:
        raise Exception("Need at least 5 background images")
    random.shuffle(backgrounds)

    clips, starts, elapsed = [], [], 0.0
    for i, (text, duration) in enumerate(slides):
        bg = backgrounds[i % len(backgrounds)]
        clips.append(create_slide(text, bg, duration, f"generated/special_{gid}_{i}.png"))
        starts.append(elapsed)
        elapsed += duration
    section_duration = elapsed

    end_bg = backgrounds[len(slides) % len(backgrounds)]
    end_clip = create_slide(END_TEXT, end_bg, 14, f"generated/special_{gid}_end.png", is_end=True)

    video = concatenate_videoclips(clips + [end_clip], method="compose")
    video, overlay_name, warnings, overlay_clip = add_random_gif_overlay(video)

    audio = AudioFileClip(audio_file)
    total = video.duration
    if audio.duration < total:
        loops = int(total / audio.duration) + 1
        audio = concatenate_audioclips([audio] * loops)
    audio = audio.subclip(0, total)
    audio = audio.fx(audio_fadein, min(1.2, total / 2))
    audio = audio.fx(audio_fadeout, min(2.0, total / 2))

    sfx_clips = build_sfx_clips(section_duration, slides[0][1], 1)
    if sfx_clips:
        audio = CompositeAudioClip([audio, *sfx_clips]).set_duration(total)
        audio.fps = 44100
    video = video.set_audio(audio)

    safe_name = "".join(c for c in name if c.isalnum() or c in (" ", "_", "-")).replace(" ", "_") or "birthday"
    output_path = f"generated/{safe_name}_special_{gid}.mp4"
    video.write_videofile(
        output_path,
        fps=24,
        codec="libx264",
        audio_codec="aac",
        temp_audiofile=f"generated/temp-audio-{gid}.m4a",
        remove_temp=True,
        threads=2,
        logger=None,
        preset="ultrafast",
    )

    video.close()
    audio.close()
    for clip in sfx_clips:
        clip.close()
    if overlay_clip is not None:
        if overlay_clip.mask is not None:
            overlay_clip.mask.close()
        overlay_clip.close()

    return output_path, _chapters(slides, starts, section_duration), warnings
