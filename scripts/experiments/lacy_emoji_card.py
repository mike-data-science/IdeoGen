"""Shared card asset for the two Lacy render experiments."""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def create_apple_emoji_card(text: str, emoji_char: str, out_path: Path) -> tuple[int, int]:
    font_size = 40
    font = ImageFont.truetype('/data/IDEOGEN/pipeline/ideogen_pipeline/captions/fonts/Inter-Bold.ttf', font_size)
    emoji_font = ImageFont.truetype('/data/IDEOGEN/pipeline/ideogen_pipeline/captions/fonts/AppleColorEmoji.ttf', 48)

    # Render emoji to image
    e_img = Image.new('RGBA', (80, 80), (0, 0, 0, 0))
    e_draw = ImageDraw.Draw(e_img)
    e_draw.text((10, 10), emoji_char, font=emoji_font, embedded_color=True)
    bbox = e_img.getbbox()
    if bbox:
        e_img = e_img.crop(bbox)

    target_h = 36
    scale = target_h / max(1, e_img.height)
    target_w = int(e_img.width * scale)
    e_img = e_img.resize((target_w, target_h), Image.Resampling.LANCZOS)

    dummy = Image.new('RGBA', (1, 1), (0, 0, 0, 0))
    d = ImageDraw.Draw(dummy)
    t_bbox = d.textbbox((0, 0), text, font=font)
    t_w = t_bbox[2] - t_bbox[0]
    t_h = t_bbox[3] - t_bbox[1]

    gap = 12
    pad_x = 22
    pad_y = 10

    card_w = t_w + gap + target_w + 2 * pad_x
    card_h = max(t_h, target_h) + 2 * pad_y
    card_r = card_h // 2  # Clean rounded pill

    img_w = card_w + 16
    img_h = card_h + 16
    card_img = Image.new('RGBA', (img_w, img_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(card_img)

    cx = 8
    cy = 8
    # Subtle drop shadow
    draw.rounded_rectangle([cx+1, cy+2, cx + card_w+1, cy + card_h+2], radius=card_r, fill=(0, 0, 0, 55))
    # Crisp white card body
    draw.rounded_rectangle([cx, cy, cx + card_w, cy + card_h], radius=card_r, fill=(255, 255, 255, 255))

    # Text in dark charcoal
    text_y = cy + (card_h - t_h) // 2 - t_bbox[1]
    draw.text((cx + pad_x, text_y), text, font=font, fill=(18, 18, 18, 255))

    # Apple Color Emoji
    emoji_x = cx + pad_x + t_w + gap
    emoji_y = cy + (card_h - target_h) // 2
    card_img.paste(e_img, (emoji_x, emoji_y), e_img)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    card_img.save(out_path)
    return img_w, img_h
