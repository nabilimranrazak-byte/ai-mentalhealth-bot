"""Check that the local vision model can see a relationship without OCR clues."""

import asyncio
import io
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "BOBA"))
from app.services.vision import MODEL, explain


async def check():
    for reverse in (False, True):
        picture = Image.new("RGB", (700, 320), "white")
        art = ImageDraw.Draw(picture)
        art.rectangle((70, 60, 270, 260), fill="#1767e3")
        art.ellipse((430, 60, 630, 260), fill="#ee3e28")
        if reverse:
            picture = picture.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        png = io.BytesIO()
        picture.save(png, format="PNG")
        answer, source = await explain(
            png.getvalue(),
            "What color is the shape on the left? Answer with just the color.",
        )
        print(source, answer, flush=True)
        assert MODEL in source
        assert ("red" if reverse else "blue") in answer.lower()
    print("Non-text screen understanding PASS", flush=True)


asyncio.run(check())
