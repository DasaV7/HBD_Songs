# services/video_service.py

from PIL import Image
if not hasattr(Image, 'ANTIALIAS'):
    Image.ANTIALIAS = Image.LANCZOS

from moviepy.editor import (
    ImageClip,
    AudioFileClip,
    concatenate_videoclips,
    concatenate_audioclips
)
from moviepy.audio.fx.all import audio_fadein, audio_fadeout

from PIL import ImageDraw, ImageFont
import random
import os
import uuid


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


def create_slide(text, background, duration, output_file, is_end=False):
    img = Image.open(background).convert("RGBA")
    img = img.resize((1280, 720), Image.LANCZOS)

    tint = random.choice([
        (42, 34, 76, 35),
        (120, 55, 94, 30),
        (34, 91, 104, 32),
        (111, 84, 40, 28),
    ])
    img = Image.alpha_composite(img, Image.new("RGBA", img.size, (0, 0, 0, 72)))
    img = Image.alpha_composite(img, Image.new("RGBA", img.size, tint))
    draw = ImageDraw.Draw(img)

    font_size = 40 if is_end else 56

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

    card_padding = 24
    card_left = max(28, x_pos - card_padding)
    card_top = max(55, y_pos - card_padding)
    card_right = min(1252, x_pos + max_width + card_padding)
    card_bottom = min(665, y_pos + text_height + card_padding)
    draw.rounded_rectangle(
        (card_left, card_top, card_right, card_bottom),
        radius=28,
        fill=(255, 255, 255, 38),
        outline=(255, 255, 255, 145),
        width=2,
    )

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

    base_video = concatenate_videoclips(base_clips, method="compose")

    # Repeat
    if repeats > 1:
        main_part = concatenate_videoclips([base_video] * repeats, method="compose")
    else:
        main_part = base_video

    # End slide
    end_text = (
        "Thank You for Watching!\n\n"
        "Please Like • Share • Comment\n"
        "And Subscribe for more videos\n\n"
        "Request Custom Video:\n"
        "https://hbdsongs.streamlit.app"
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

    # Audio
    total_duration = final_video.duration
    if audio.duration < total_duration:
        loops = int(total_duration / audio.duration) + 1
        audio = concatenate_audioclips([audio] * loops)

    audio = audio.subclip(0, total_duration)
    audio = audio.fx(audio_fadein, min(1.2, total_duration / 2))
    audio = audio.fx(audio_fadeout, min(2.0, total_duration / 2))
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

    return output_path, used_files
