"""Draw a bounded, non-interactive preview of the latest assistant reply."""

from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont


@lru_cache(maxsize=4)
def font(size):
    return ImageFont.truetype("segoeui.ttf", size)


def bubble_image(message, n, below=False, tip=0.5):
    img = Image.new("RGBA", (n, n))
    draw = ImageDraw.Draw(img)
    face = font(round(n * 0.054))
    pad = round(n * 0.055)
    line = round(n * 0.075)
    lines = [""]
    for word in message.split():
        # Long URLs and languages without spaces also need a hard wrap.
        if lines[-1] and face.getlength(lines[-1] + " " + word) > n - 2 * pad:
            lines.append("")
        if lines[-1]:
            lines[-1] += " "
        for ch in word:
            if face.getlength(lines[-1] + ch) > n - 2 * pad:
                lines.append("")
            lines[-1] += ch
        if len(lines) > 4:
            lines = lines[:4]
            lines[3] = lines[3][:-2].rstrip() + "…"
            break
    height = len(lines) * line + pad * 2
    y = pad if below else n - height - pad
    cream, ink = "#fffaf0", "#4c3028"
    draw.rounded_rectangle(
        (1, y, n - 2, y + height), radius=pad, fill=cream, outline="#ae704b", width=2
    )
    x = round(n * min(0.84, max(0.16, tip)))
    base = y if below else y + height
    tail = [(x - pad, base), (x, base + (-pad if below else pad - 1)), (x + pad, base)]
    draw.polygon(tail, fill=cream)
    draw.line(tail, fill="#ae704b", width=2)
    for i, text in enumerate(lines):
        draw.text((pad, y + pad + i * line), text, font=face, fill=ink, anchor="lt")
    return img
