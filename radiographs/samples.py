import io
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFont


SAMPLE_WIDTH = 960
SAMPLE_HEIGHT = 560


def synthetic_radiograph(number, total=50):
    """Return a clearly watermarked, procedural image for interface testing only."""
    rng = random.Random(number * 7919 + 2026)
    x = np.arange(SAMPLE_WIDTH, dtype=np.float32)[None, :]
    y = np.arange(SAMPLE_HEIGHT, dtype=np.float32)[:, None]
    vignette = 1 - 0.4 * (((x - SAMPLE_WIDTH / 2) / (SAMPLE_WIDTH / 2)) ** 2)
    band = 8 * np.sin((y + number * 3) / 29)
    noise = np.random.default_rng(number * 7919 + 2026).random((SAMPLE_HEIGHT, SAMPLE_WIDTH)) * 7
    pixels = Image.fromarray(np.clip((24 + band + noise) * vignette, 5, 70).astype(np.uint8), mode="L")

    image = pixels.convert("RGB")
    draw = ImageDraw.Draw(image, "RGBA")
    bone = (178, 184, 180, 150)
    bone_edge = (216, 220, 214, 170)
    pulp = (26, 30, 30, 220)
    draw.arc((75, 95, 885, 555), 200, 340, fill=bone, width=18)
    draw.arc((80, 10, 880, 466), 20, 160, fill=bone, width=13)
    draw.arc((112, 132, 848, 495), 205, 335, fill=(125, 132, 130, 100), width=3)

    for row, baseline, direction in ((0, 240, 1), (1, 318, -1)):
        for index in range(16):
            x = 142 + index * 45 + rng.randint(-3, 3)
            center_offset = abs(index - 7.5) / 7.5
            crown_w = int(25 - center_offset * 5 + rng.randint(-2, 2))
            crown_h = rng.randint(38, 53)
            root_h = rng.randint(36, 76)
            crown_top = baseline - crown_h if row == 0 else baseline
            crown_bottom = baseline if row == 0 else baseline + crown_h
            box = (x - crown_w // 2, crown_top, x + crown_w // 2, crown_bottom)
            draw.rounded_rectangle(box, radius=9, fill=bone, outline=bone_edge, width=2)
            draw.ellipse((x - 4, crown_top + 7, x + 4, crown_bottom - 7), fill=pulp)
            root_start = crown_top if row == 0 else crown_bottom
            root_end = root_start - root_h if row == 0 else root_start + root_h
            for root_shift in (-5, 5):
                draw.line((x + root_shift, root_start, x + root_shift * 2, root_end), fill=bone_edge, width=4)
            draw.line((x, root_start + direction * 8, x, root_end - direction * 4), fill=pulp, width=2)

    # Random non-semantic texture; no pixels are labeled as a real finding.
    for _ in range(90):
        x, y = rng.randrange(70, 890), rng.randrange(70, 500)
        radius = rng.randrange(1, 5)
        shade = rng.randrange(55, 115)
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=(shade, shade, shade, 80))

    font = ImageFont.load_default()
    watermark = "IMAGEN SINTETICA DE PRUEBA - NO CLINICA"
    draw.rectangle((0, SAMPLE_HEIGHT - 47, SAMPLE_WIDTH, SAMPLE_HEIGHT), fill=(8, 14, 16, 205))
    draw.text((18, SAMPLE_HEIGHT - 33), watermark, font=font, fill=(255, 224, 90, 255))
    draw.text((SAMPLE_WIDTH - 115, 14), f"DEMO {number:02d}/{total:02d}", font=font, fill=(255, 224, 90, 255))

    result = io.BytesIO()
    image.save(result, format="PNG", optimize=True)
    result.seek(0)
    return result
