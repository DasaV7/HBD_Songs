# services/video_service.py

from PIL import Image
if not hasattr(Image, 'ANTIALIAS'):
    Image.ANTIALIAS = Image.LANCZOS

from moviepy.editor import (
    ImageClip,
    AudioFileClip,
    concatenate_videoclips,
    concatenate_audioclips,
    CompositeAudioClip,
    CompositeVideoClip,
    VideoClip,
)
from moviepy.audio.fx.all import audio_fadein, audio_fadeout

from PIL import ImageDraw, ImageFont
import numpy as np
import random
import os
import uuid
import shutil
import subprocess

import imageio_ffmpeg


SFX_DIR = "assets/sfx"

COLORS = [
    "#FF9AA2", "#FFDAC1", "#E2F0CB", "#B5EAD7",
    "#C7CEEA", "#A0C4FF", "#FFD6A5", "#FFB7B2",
    "#FFD700", "#FF69B4"
]

FONT_CANDIDATES = [
    "assets/fonts/Poppins-Bold.ttf",
    "assets/fonts/Poppins-SemiBold.ttf",
    "assets/fonts/Montserrat-Bold.ttf",
]


def get_media_files(folder, extensions):
    if not os.path.exists(folder):
        return []
    return [
        os.path.join(folder, f)
        for f in os.listdir(folder)
        if f.lower().endswith(extensions)
    ]


def create_vignette_clip(size, duration):
    """Static soft-edge vignette that gives every video a cinematic finish."""
    width, height = size
    y, x = np.ogrid[:height, :width]
    dx = (x - width / 2) / (width / 2)
    dy = (y - height / 2) / (height / 2)
    distance = np.sqrt(dx ** 2 + dy ** 2) / np.sqrt(2)
    alpha = np.clip((distance - 0.55) / 0.45, 0, 1) ** 1.6 * 0.38
    mask = ImageClip(alpha.astype(np.float32), ismask=True)
    black = ImageClip(np.zeros((height, width, 3), dtype=np.uint8))
    return black.set_mask(mask).set_duration(duration)


def load_sfx(filename, start, volume, max_duration=None):
    path = os.path.join(SFX_DIR, filename)
    if not os.path.exists(path):
        return None
    clip = AudioFileClip(path)
    end = min(clip.duration, max_duration) if max_duration else clip.duration
    return clip.subclip(0, end).volumex(volume).set_start(start)


def build_sfx_clips(section_duration, intro_duration, repeats):
    """Tick at the start, a sting on each 'Happy Birthday' slide, and a chime on the end card."""
    clips = [load_sfx("tick_tock.mp3", 0, 0.08, max_duration=4)]
    clips += [
        load_sfx("game_show.mp3", r * section_duration + intro_duration, 0.20)
        for r in range(repeats)
    ]
    clips.append(load_sfx("magic_chime.mp3", repeats * section_duration, 0.25))
    return [clip for clip in clips if clip is not None]


def create_gif_overlay_clip(gif_path, frame_size, opacity):
    """Decode a short GIF segment as an RGB clip with an alpha mask."""
    frame_width, frame_height = frame_size
    sample_fps = 8
    sample_interval = 1 / sample_fps
    max_duration = random.uniform(3.5, 6.0)

    with Image.open(gif_path) as gif:
        source_width, source_height = gif.size
        if source_width <= 0 or source_height <= 0:
            raise ValueError("GIF has invalid dimensions")

        if source_width / source_height > 1.45:
            max_width = int(frame_width * random.uniform(0.62, 0.88))
            max_height = int(frame_height * random.uniform(0.55, 0.82))
        else:
            max_width = int(frame_width * random.uniform(0.34, 0.52))
            max_height = int(frame_height * random.uniform(0.38, 0.58))
        scale = min(max_width / source_width, max_height / source_height, 1.35)
        overlay_size = (
            max(1, round(source_width * scale)),
            max(1, round(source_height * scale)),
        )

        rgb_frames = []
        alpha_frames = []
        elapsed = 0.0
        next_sample = 0.0
        gif_frames = getattr(gif, "n_frames", 1)

        for frame_index in range(gif_frames):
            gif.seek(frame_index)
            frame_duration = max(gif.info.get("duration", 100), 20) / 1000
            frame_end = elapsed + frame_duration
            rgba = None

            while next_sample < min(frame_end, max_duration):
                if rgba is None:
                    frame = gif.convert("RGBA")
                    if frame.size != overlay_size:
                        frame = frame.resize(overlay_size, Image.LANCZOS)
                    rgba = np.asarray(frame, dtype=np.uint8)
                    rgb = rgba[:, :, :3]
                    alpha = rgba[:, :, 3].astype(np.float32) / 255.0 * opacity
                rgb_frames.append(rgb)
                alpha_frames.append(alpha)
                next_sample += sample_interval

            elapsed = frame_end
            if elapsed >= max_duration:
                break

        if not rgb_frames:
            raise ValueError("GIF contains no decodable animation frames")

        clip_duration = min(elapsed, max_duration)
        if clip_duration <= 0:
            raise ValueError("GIF animation has no usable duration")

    def frame_at_time(frames, time):
        frame_index = min(int(time * sample_fps), len(frames) - 1)
        return frames[frame_index]

    def fade_envelope(time):
        return min(1.0, time / 0.6, max(0.0, (clip_duration - time) / 0.6))

    overlay_clip = VideoClip(
        make_frame=lambda time: frame_at_time(rgb_frames, time),
        duration=clip_duration,
    )
    alpha_clip = VideoClip(
        make_frame=lambda time: frame_at_time(alpha_frames, time) * fade_envelope(time),
        ismask=True,
        duration=clip_duration,
    )
    return overlay_clip.set_mask(alpha_clip)


def add_random_gif_overlay(video, folder="assets/overlays"):
    """Add a vignette and one randomly chosen readable GIF; keep the video usable if no GIF decodes."""
    candidates = get_media_files(folder, (".gif",))
    random.shuffle(candidates)
    failures = []
    vignette = create_vignette_clip(video.size, video.duration)

    for gif_path in candidates:
        overlay_clip = None
        try:
            overlay_clip = create_gif_overlay_clip(
                gif_path,
                video.size,
                opacity=random.uniform(0.32, 0.55),
            )
            width, height = overlay_clip.size
            max_x = max(0, video.w - width)
            max_y = max(0, video.h - height)
            x = random.choice([0, max_x, max_x // 2])
            y = random.choice([0, max_y, max_y // 2])
            start_max = max(0, video.duration - overlay_clip.duration)
            start = random.uniform(0, start_max) if start_max else 0
            composed = CompositeVideoClip(
                [
                    video,
                    vignette,
                    overlay_clip.set_start(start).set_position((x, y)),
                ],
                size=video.size,
            )
            return composed, os.path.basename(gif_path), failures, overlay_clip
        except (OSError, EOFError, ValueError, SyntaxError) as error:
            failures.append(f"{os.path.basename(gif_path)}: {error}")
            print(f"Skipping unreadable GIF overlay {gif_path}: {error}")
            if overlay_clip is not None:
                overlay_clip.close()
                if overlay_clip.mask is not None:
                    overlay_clip.mask.close()

    composed = CompositeVideoClip([video, vignette], size=video.size)
    return composed, None, failures, None


def get_text_position(filename: str, is_end: bool = False):
    name = filename.lower().replace("_", " ").replace("-", " ").replace(".", " ")

    if "top left" in name:
        return "right", 390
    elif "top right" in name:
        return "left", 390
    elif "bottom left" in name:
        return "right", 150
    elif "bottom right" in name:
        return "left", 150
    elif "left" in name and "right" not in name:
        return "right", 280
    elif "right" in name and "left" not in name:
        return "left", 280
    else:
        return "left", 160 if is_end else 240


def draw_end_buttons(draw):
    """Like and Subscribe pills for the end card; YouTube end-screen elements must be added in Studio."""
    font = None
    for fpath in FONT_CANDIDATES:
        try:
            font = ImageFont.truetype(fpath, 34)
            break
        except OSError:
            continue
    if font is None:
        font = ImageFont.load_default()

    for left, right, label, color in (
        (340, 580, "Like", "#FF9AA2"),
        (660, 960, "Subscribe", "#A0C4FF"),
    ):
        draw.rounded_rectangle((left, 586, right, 640), radius=27, fill=color)
        draw.text(((left + right) // 2, 613), label, font=font, fill="#FFFFFF", anchor="mm")


def create_slide(text, background, duration, output_file, is_end=False):
    img = Image.open(background).convert("RGBA")
    img = img.resize((1280, 720), Image.LANCZOS)

    tint = random.choice([
        (42, 34, 76, 12),
        (120, 55, 94, 10),
        (34, 91, 104, 11),
        (111, 84, 40, 9),
    ])
    img = Image.alpha_composite(img, Image.new("RGBA", img.size, tint))
    draw = ImageDraw.Draw(img)

    font_size = 36 if is_end else 56

    font = None
    for fpath in FONT_CANDIDATES:
        try:
            font = ImageFont.truetype(fpath, font_size)
            break
        except:
            continue
    if font is None:
        font = ImageFont.load_default()

    filename = os.path.basename(background)
    side, y_pos = get_text_position(filename, is_end=is_end)

    lines = text.split("\n")
    line_widths = []
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font)
        line_widths.append(bbox[2] - bbox[0])
    max_width = max(line_widths, default=0)

    # ========== TRUE RIGHT ALIGNMENT (safe) ==========
    if side == "right":
        right_edge = 1190          # safe right edge inside white box
        align = "right"

        # Calculate starting x so the longest line ends at right_edge
        x_pos = right_edge - max_width
        if x_pos < 60:
            x_pos = 60

    else:
        x_pos = 80
        align = "left"

    # Vertical position
    try:
        bbox = draw.multiline_textbbox((0, 0), text, font=font, spacing=12)
        text_height = bbox[3] - bbox[1]
    except:
        text_height = 140

    y_pos = max(120, min(y_pos, 580 - text_height))

    accent_colors = ["#FFE1EA", "#FFF0CB", "#DDF7F0", "#E6E8FF"]
    for _ in range(12):
        x = random.choice([random.randint(45, 180), random.randint(1100, 1235)])
        y = random.randint(100, 620)
        size = random.randint(4, 9)
        draw.ellipse(
            (x, y, x + size, y + size),
            fill=random.choice(accent_colors),
        )

    # Draw shadow
    draw.multiline_text(
        (x_pos + 3, y_pos + 3),
        text,
        font=font,
        fill=(0, 0, 0, 180),
        spacing=12,
        align=align
    )

    # Main text
    draw.multiline_text(
        (x_pos, y_pos),
        text,
        font=font,
        fill=random.choice(COLORS),
        spacing=12,
        align=align
    )

    # Frame (larger size)
    if is_end:
        draw.rounded_rectangle(
            (20, 70, 1260, 650),          # ← Bigger box
            radius=30,
            outline=(255, 255, 255, 170),
            width=1
        )
        draw_end_buttons(draw)
    else:
        draw.rounded_rectangle(
            (25, 70, 1260, 650),          # ← Bigger box
            radius=30,
            outline=(255, 255, 255, 160),
            width=2
        )

    img = img.convert("RGB")
    img.save(output_file, quality=90)

    clip = (ImageClip(output_file)
            .set_duration(duration)
            .fadein(0.8)
            .fadeout(0.8))
    return clip
    

def create_ambient_loop(video_path, minutes=60):
    """Loop a rendered video into a long screensaver-style file by stream copy (no re-encode)."""
    output_path = os.path.splitext(video_path)[0] + f"_{minutes}min_loop.mp4"
    ffmpeg_exe = shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()
    subprocess.run(
        [
            ffmpeg_exe, "-y", "-loglevel", "error",
            "-stream_loop", "-1", "-i", video_path,
            "-t", str(minutes * 60), "-c", "copy", output_path,
        ],
        check=True,
    )
    return output_path


def create_video(name: str, message: str, audio_file: str, repeats: int = 1):
    repeats = max(1, min(5, int(repeats)))
    os.makedirs("generated", exist_ok=True)
    generation_id = uuid.uuid4().hex[:8]

    audio = AudioFileClip(audio_file)
    background_images = get_media_files("assets/backgrounds", (".jpg", ".jpeg", ".png"))

    if len(background_images) < 5:
        raise Exception("Need at least 5 background images")

    random.shuffle(background_images)

    used_files = {
        "audio": os.path.basename(audio_file),
        "images": [],
        "videos": []
    }

    base_clips = []

    # 1. Intro
    intro_text = f"A Special Birthday Video\nFor\n{name}"
    base_clips.append(create_slide(
        intro_text,
        background_images[0],
        7,
        f"generated/slide_intro_{generation_id}.png",
    ))
    used_files["images"].append(os.path.basename(background_images[0]))

    # 2. Main slides
    main_texts = [
        f"Happy Birthday\n{name}",
        "Wishing You\nAll the Happiness",
        message,
        "May Your Day\nBe Full of Joy",
        "Celebrate Your\nSpecial Day!",
        f"Cheers to You\n{name}",
        "Lots of Love &\nBest Wishes",
        "Have an Amazing\nBirthday!"
    ]

    for i, text in enumerate(main_texts):
        bg = background_images[(i + 1) % len(background_images)]
        used_files["images"].append(os.path.basename(bg))
        base_clips.append(create_slide(
            text,
            bg,
            12,
            f"generated/slide_{generation_id}_{i}.png",
        ))

    # YouTube chapters: start at 0:00, each at least 10s long.
    # The intro (7s) is folded into the first main slide so the first chapter sits at 0:00.
    section_duration = sum(clip.duration for clip in base_clips)
    slide_starts = [0.0]
    for clip in base_clips:
        slide_starts.append(slide_starts[-1] + clip.duration)
    chapters = []
    for r in range(repeats):
        for i, text in enumerate(main_texts):
            start = 0.0 if (r == 0 and i == 0) else r * section_duration + slide_starts[i + 1]
            chapters.append((start, " ".join(text.split())[:60]))
    chapters.append((repeats * section_duration, "Thank You for Watching"))
    used_files["chapters"] = chapters

    base_video = concatenate_videoclips(base_clips, method="compose")

    # Repeat
    if repeats > 1:
        main_part = concatenate_videoclips([base_video] * repeats, method="compose")
    else:
        main_part = base_video

    # End slide
    end_text = (
        "Thank You for Watching!\n"
        "Watch more birthday videos in our playlists:\n"
        "Elegant Birthday Screensavers\n"
        "Happy Birthday Videos 2026\n\n"
        "Custom video for your loved one?\n"
        "hbdsongs.streamlit.app"
    )
    end_clip = create_slide(
        end_text,
        background_images[-1],
        14,
        f"generated/slide_end_{generation_id}.png",
        is_end=True,
    )
    used_files["images"].append(os.path.basename(background_images[-1]))

    final_video = concatenate_videoclips([main_part, end_clip], method="compose")
    final_video, overlay_name, overlay_warnings, overlay_clip = add_random_gif_overlay(
        final_video
    )
    if overlay_name:
        used_files["overlays"] = [overlay_name]
    else:
        used_files["overlays"] = []
    used_files["overlay_warnings"] = overlay_warnings

    # Audio
    total_duration = final_video.duration
    if audio.duration < total_duration:
        loops = int(total_duration / audio.duration) + 1
        audio = concatenate_audioclips([audio] * loops)

    audio = audio.subclip(0, total_duration)
    audio = audio.fx(audio_fadein, min(1.2, total_duration / 2))
    audio = audio.fx(audio_fadeout, min(2.0, total_duration / 2))

    sfx_clips = build_sfx_clips(base_video.duration, base_clips[0].duration, repeats)
    if sfx_clips:
        audio = CompositeAudioClip([audio, *sfx_clips]).set_duration(total_duration)
        audio.fps = 44100
    final_video = final_video.set_audio(audio)

    # Export
    safe_name = "".join(c for c in name if c.isalnum() or c in (" ", "_", "-")).replace(" ", "_")
    output_path = f"generated/{safe_name}_{generation_id}.mp4"

    final_video.write_videofile(
        output_path,
        fps=24,
        codec="libx264",
        audio_codec="aac",
        temp_audiofile=f"generated/temp-audio-{generation_id}.m4a",
        remove_temp=True,
        threads=2,
        logger=None,
        preset="ultrafast"
    )

    final_video.close()
    audio.close()
    if overlay_clip is not None:
        if overlay_clip.mask is not None:
            overlay_clip.mask.close()
        overlay_clip.close()
    for clip in sfx_clips:
        clip.close()

    return output_path, used_files
