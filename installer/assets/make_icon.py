"""Generate the Aura Player Windows icon locally.

Design: Khmer flag (blue/red/blue with a white Angkor Wat silhouette) plus a
media play badge and small equalizer bars. Run with: python make_icon.py
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

SIZE = 1024
BLUE_TOP = (8, 50, 112)
BLUE_BOTTOM = (18, 82, 160)
RED = (211, 42, 48)
WHITE = (255, 255, 255)
DEEP_BLUE = (5, 34, 82)

HERE = Path(__file__).resolve().parent
ICO_PATH = HERE / "aura.ico"
PREVIEW_PATH = HERE / "aura_icon_preview.png"


def rounded_mask(size: int, radius: int) -> Image.Image:
    mask = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle((0, 0, size - 1, size - 1), radius=radius, fill=255)
    return mask


def gradient_blue(size: int) -> Image.Image:
    image = Image.new("RGB", (size, size))
    pixels = image.load()
    for y in range(size):
        t = y / (size - 1)
        color = tuple(int(a + (b - a) * t) for a, b in zip(BLUE_TOP, BLUE_BOTTOM))
        for x in range(size):
            pixels[x, y] = color
    return image


def build() -> Image.Image:
    image = gradient_blue(SIZE).convert("RGBA")
    draw = ImageDraw.Draw(image, "RGBA")

    # Khmer flag bands: blue / red / blue.
    draw.rectangle((0, 300, SIZE, 724), fill=RED + (255,))

    # Simplified Angkor Wat silhouette in white on the red band.
    temple = WHITE + (255,)
    for cx in (330, 694):
        draw.polygon(
            [(cx, 410), (cx - 42, 548), (cx + 42, 548)], fill=temple
        )
        draw.rectangle((cx - 32, 548, cx + 32, 636), fill=temple)
    draw.polygon([(512, 300), (452, 480), (572, 480)], fill=temple)
    draw.rectangle((472, 480, 552, 636), fill=temple)
    draw.polygon([(512, 300), (496, 344), (528, 344)], fill=temple)
    draw.polygon([(236, 704), (788, 704), (744, 646), (280, 646)], fill=temple)
    draw.rectangle((300, 628, 724, 646), fill=temple)
    draw.rectangle((344, 606, 680, 628), fill=temple)

    # Soft shadow under the media badge.
    shadow = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    shadow_draw = ImageDraw.Draw(shadow)
    shadow_draw.ellipse((356, 366, 668, 678), fill=(0, 0, 0, 130))
    shadow = shadow.filter(ImageFilter.GaussianBlur(26))
    image.alpha_composite(shadow)

    draw = ImageDraw.Draw(image, "RGBA")

    # Media signature: play badge with a deep-blue keyline.
    draw.ellipse((360, 372, 664, 676), fill=DEEP_BLUE + (255,),
                 outline=WHITE + (245,), width=16)
    draw.polygon(
        [(466, 430), (466, 618), (618, 524)],
        fill=WHITE + (255,),
    )

    # Equalizer bars in the lower blue band.
    for left, height in ((420, 58), (484, 96), (548, 74)):
        draw.rounded_rectangle(
            (left, 898 - height, left + 28, 898),
            radius=14,
            fill=WHITE + (220,),
        )

    # Rounded tile + subtle inner highlight.
    draw.rounded_rectangle(
        (10, 10, SIZE - 11, SIZE - 11),
        radius=214,
        outline=WHITE + (70,),
        width=10,
    )
    image.putalpha(rounded_mask(SIZE, 220))
    return image


def main() -> None:
    icon = build()
    icon.save(PREVIEW_PATH)
    icon.save(
        ICO_PATH,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48),
               (64, 64), (128, 128), (256, 256)],
    )
    print(f"wrote {ICO_PATH}")
    print(f"wrote {PREVIEW_PATH}")


if __name__ == "__main__":
    main()
