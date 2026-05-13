"""
Generate the 8 demo plate images and the artifacts that consume them.

Outputs (idempotent - truncate and rewrite):
  1. <repo>/frontend/src/assets/plates/*.png  (8 PNGs, deterministic bytes)
  2. <backend>/plate-recognizer/config.json    (sha256 -> plate-or-null)
  3. <repo>/frontend/src/lib/plates.json       ([{filename, plate, recognizable, role}])

The set is 5 students + 2 walkups + 1 unrecognizable - just enough to
reach every gate decision (allow_reservation, allow_walkup, deny_full,
deny_unrecognized, deny_already_inside) without cluttering the page.

Determinism matters: the plate-recognizer hashes uploaded image bytes with
sha256 and looks up the digest. Re-running this script produces the same
bytes for the same input, so the digests in config.json stay stable.

The output directory is also pruned of any PNGs the current spec set no
longer produces, so shrinking the set never leaves orphans on disk.
"""

import hashlib
import io
import json
import random
import string
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, cast

from PIL import Image, ImageDraw, ImageFilter, ImageFont

SCRIPT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = SCRIPT_DIR.parent
REPO_DIR = BACKEND_DIR.parent

FRONTEND_PLATES_DIR = REPO_DIR / "frontend" / "src" / "assets" / "plates"
FRONTEND_MANIFEST = REPO_DIR / "frontend" / "src" / "lib" / "plates.json"
RECOGNIZER_CONFIG = BACKEND_DIR / "plate-recognizer" / "config.json"

MASTER_SEED = 20260510

PLATE_LETTERS = "".join(c for c in string.ascii_uppercase if c not in {"I", "O", "Q", "U"})

Role = Literal["student", "walkup", "unknown"]


@dataclass(frozen=True)
class _Spec:
    filename: str
    role: Role
    plate: str | None


def main() -> int:
    FRONTEND_PLATES_DIR.mkdir(parents=True, exist_ok=True)
    FRONTEND_MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    RECOGNIZER_CONFIG.parent.mkdir(parents=True, exist_ok=True)

    rng = random.Random(MASTER_SEED)
    specs = _build_specs(rng)
    config: dict[str, str | None] = {}
    manifest: list[dict[str, object]] = []
    expected_filenames = {spec.filename for spec in specs}

    for spec in specs:
        image_bytes = _render(spec)
        out_path = FRONTEND_PLATES_DIR / spec.filename
        out_path.write_bytes(image_bytes)
        digest = hashlib.sha256(image_bytes).hexdigest()
        config[digest] = spec.plate
        manifest.append(
            {
                "filename": spec.filename,
                "plate": spec.plate,
                "recognizable": spec.plate is not None,
                "role": spec.role,
            }
        )

    # Drop any PNGs from earlier runs that the current spec set no longer
    # produces. Without this, shrinking the set would leave orphans on
    # disk that the frontend's import.meta.glob would still pick up.
    for path in FRONTEND_PLATES_DIR.glob("*.png"):
        if path.name not in expected_filenames:
            path.unlink()

    RECOGNIZER_CONFIG.write_text(
        json.dumps(config, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    FRONTEND_MANIFEST.write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {len(specs)} images to {FRONTEND_PLATES_DIR}")
    print(f"wrote recognizer config to {RECOGNIZER_CONFIG}")
    print(f"wrote frontend manifest to {FRONTEND_MANIFEST}")
    return 0


def _build_specs(rng: random.Random) -> list[_Spec]:
    specs: list[_Spec] = []
    used: set[str] = set()

    # 5 students + 2 walkups + 1 unrecognizable. Enough to demo every
    # gate decision (allow_reservation, allow_walkup, deny_*) without
    # cluttering the simulate page.
    for index in range(1, 6):
        plate = _unique_plate(rng, used)
        specs.append(
            _Spec(
                filename=f"student-{index:02d}.png",
                role="student",
                plate=plate,
            )
        )
    for index in range(1, 3):
        plate = _unique_plate(rng, used)
        specs.append(
            _Spec(
                filename=f"walkup-{index:02d}.png",
                role="walkup",
                plate=plate,
            )
        )
    specs.append(
        _Spec(
            filename="unknown-01.png",
            role="unknown",
            plate=None,
        )
    )
    return specs


def _unique_plate(rng: random.Random, used: set[str]) -> str:
    while True:
        plate = _generate_plate(rng)
        if plate not in used:
            used.add(plate)
            return plate


def _generate_plate(rng: random.Random) -> str:
    letters_a = "".join(rng.choice(PLATE_LETTERS) for _ in range(2))
    digits = "".join(rng.choice(string.digits) for _ in range(3))
    letters_b = "".join(rng.choice(PLATE_LETTERS) for _ in range(2))
    return f"{letters_a}{digits}{letters_b}"


def _render(spec: _Spec) -> bytes:
    width, height = 480, 150
    image = Image.new("RGB", (width, height), color=(248, 248, 248))
    draw = ImageDraw.Draw(image)
    rng = random.Random(spec.filename)

    if spec.plate is not None:
        font = _pick_font(80)
        chunks = (spec.plate[0:2], spec.plate[2:5], spec.plate[5:7])
        gap = 22
        chunk_widths: list[int] = []
        chunk_heights: list[int] = []
        for chunk in chunks:
            bbox = draw.textbbox((0, 0), chunk, font=font)
            chunk_widths.append(int(bbox[2] - bbox[0]))
            chunk_heights.append(int(bbox[3] - bbox[1]))
        total_w = sum(chunk_widths) + gap * (len(chunks) - 1)
        text_h = max(chunk_heights)
        x = (width - total_w) // 2
        y = (height - text_h) // 2 - 5
        for chunk, w in zip(chunks, chunk_widths, strict=True):
            draw.text((x, y), chunk, font=font, fill=(20, 20, 30))
            x += w + gap

        _add_specks(draw, width, height, rng, count=rng.randint(15, 25), max_radius=1)
        _add_grain(image, rng, amount=1.2, strength=140)
        image = image.filter(ImageFilter.GaussianBlur(radius=0.3))
    else:
        for _ in range(rng.randint(180, 220)):
            cx = rng.randint(8, width - 8)
            cy = rng.randint(8, height - 8)
            r = rng.randint(4, 18)
            shade = rng.randint(50, 210)
            draw.ellipse(
                [(cx - r, cy - r), (cx + r, cy + r)],
                fill=(shade, shade, shade),
            )
        _add_specks(draw, width, height, rng, count=rng.randint(80, 110), max_radius=2)
        image = image.filter(ImageFilter.GaussianBlur(radius=5.0))

    return _png_bytes(image)


def _add_specks(
    draw: ImageDraw.ImageDraw,
    width: int,
    height: int,
    rng: random.Random,
    count: int,
    max_radius: int,
) -> None:
    for _ in range(count):
        x = rng.randint(0, width - 1)
        y = rng.randint(0, height - 1)
        r = rng.randint(1, max_radius)
        shade = rng.randint(170, 230)
        draw.ellipse(
            [(x - r, y - r), (x + r, y + r)],
            fill=(shade, shade, shade),
        )


def _add_grain(
    image: Image.Image,
    rng: random.Random,
    amount: float,
    strength: int,
) -> None:
    """
    Sprinkle low-contrast per-pixel noise into the image in place.

    `amount` is the fraction of pixels to perturb (0.03 = 3%). `strength`
    is the maximum absolute brightness shift applied to each touched
    channel; the actual shift is drawn uniformly from [-strength, strength].
    Tuned to give plates a slight camera-grain texture without obscuring
    the digits.
    """
    pixels = image.load()
    if pixels is None:
        return
    width, height = image.size
    n = int(width * height * amount)
    for _ in range(n):
        x = rng.randint(0, width - 1)
        y = rng.randint(0, height - 1)
        pixel = cast(tuple[int, int, int], pixels[x, y])
        r, g, b = pixel
        delta = rng.randint(-strength, strength)
        pixels[x, y] = (
            max(0, min(255, r + delta)),
            max(0, min(255, g + delta)),
            max(0, min(255, b + delta)),
        )


def _png_bytes(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


def _pick_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


if __name__ == "__main__":
    raise SystemExit(main())
