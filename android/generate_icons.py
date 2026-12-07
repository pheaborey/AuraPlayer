"""Generate Android launcher icons from the shared Windows ICO asset."""

from __future__ import annotations

from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "installer" / "assets" / "aura.ico"
RES = HERE / "app" / "src" / "main" / "res"

LEGACY = {
    "mipmap-mdpi": 48,
    "mipmap-hdpi": 72,
    "mipmap-xhdpi": 96,
    "mipmap-xxhdpi": 144,
    "mipmap-xxxhdpi": 192,
}
FOREGROUND = {
    "mipmap-mdpi": 108,
    "mipmap-hdpi": 162,
    "mipmap-xhdpi": 216,
    "mipmap-xxhdpi": 324,
    "mipmap-xxxhdpi": 432,
}
HERO_SIZE = 256


def source_image() -> Image.Image:
    image = Image.open(SOURCE)
    if image.format == "ICO":
        image = image.ico.getimage(max(image.ico.sizes()))
    return image.convert("RGBA")


def main() -> None:
    base = source_image()
    for folder, size in LEGACY.items():
        target = RES / folder
        target.mkdir(parents=True, exist_ok=True)
        icon = base.resize((size, size), Image.Resampling.LANCZOS)
        icon.save(target / "ic_launcher.png")
        icon.save(target / "ic_launcher_round.png")

    for folder, size in FOREGROUND.items():
        target = RES / folder
        target.mkdir(parents=True, exist_ok=True)
        art_size = int(size * 0.70)
        art = base.resize((art_size, art_size), Image.Resampling.LANCZOS)
        canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        offset = (size - art_size) // 2
        canvas.alpha_composite(art, (offset, offset))
        canvas.save(target / "ic_launcher_foreground.png")

    hero_dir = RES / "drawable-nodpi"
    hero_dir.mkdir(parents=True, exist_ok=True)
    base.resize((HERO_SIZE, HERO_SIZE), Image.Resampling.LANCZOS).save(
        hero_dir / "ic_launcher_hero.png"
    )

    print("Android launcher icons generated.")


if __name__ == "__main__":
    main()
