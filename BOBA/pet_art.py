"""Procedural vector animation for the desktop tabby. Coordinates use a 256-unit canvas."""

from functools import lru_cache
from math import cos, pi, sin

import aggdraw
from PIL import Image

INK = "#321e1c"
FUR = "#99552e"
MILK = "#fff4db"
PEACH = "#ff997a"
symbol = lru_cache(maxsize=100)(aggdraw.Symbol)


def frame(
    t,
    size=224,
    gaze=(0, 0),
    pet_age=10,
    asleep=False,
    held=False,
    walking=0,
    face="idle",
):
    image = Image.new("RGBA", (size, size))
    d = aggdraw.Draw(image)
    scale = size / 256

    def place(x=0, y=0, angle=0, flip=1, z=1):
        a, b = scale * z * cos(angle), scale * z * sin(angle)
        d.settransform((flip * a, -b, x * scale, flip * b, a, y * scale))

    def path(shape, color=None, line=0, stroke=INK):
        pen = aggdraw.Pen(stroke, line) if line else None
        brush = aggdraw.Brush(color) if color else None
        d.symbol((0, 0), symbol(shape), pen, brush)

    def oval(x, y, w, h, c):
        d.ellipse((x - w, y - h, x + w, y + h), aggdraw.Brush(c))

    wave = sin(t * 2.4)
    stride = t * 10
    gentle = face == "gentle"
    curious = face in ("thinking", "curious")
    if walking:
        gaze = (-0.9, 0.1)
    happy = pet_age < 1.5
    enthusiasm = min(1, pet_age * 6, max(0, 1.5 - pet_age) * 5)
    bounce = sin(pi * min(1, pet_age / 0.48))
    lift = 8 * bounce + (9 if held else 0)
    if walking:
        lift += 4 * abs(sin(stride))
    place(113, 180 - lift)
    path("M-61 0 Q-87 42 -51 47 Q-2 55 68 45 Q108 47 103 20 Q98 -7 60 -21 Z", FUR, 4)
    path("M49 13 Q90 17 98 11 L101 24 Q87 33 49 13", "#60341f")
    place(191, 207 - lift, 0.16 * sin(t * 1.7))
    path(
        "M-13 -3 C25 -5 15 -52 16 -68 C17 -89 43 -92 46 -68 C52 0 28 35 -17 15", FUR, 4
    )
    path("M18 -58 L18 -68 C19 -86 41 -88 44 -68 L45 -57 Q29 -48 18 -58", INK)
    path("M17 -42 Q30 -34 45 -41 L44 -29 Q31 -21 17 -31 Z", "#633621")
    path("M13 -15 Q24 -7 40 -11 L34 0 Q17 3 9 -6 Z", "#633621")
    # Local coordinates for the skull, with ears hinged at their bases.
    x = 111 + gaze[0] * 3
    y = 132 + (10 if asleep else 0) + 2.3 * wave - lift
    tilt = -0.14 * enthusiasm if happy else (0.09 if held else 0.027 * sin(t * 1.6))

    if not happy and not asleep:
        if gentle:
            tilt = -0.095
            y += 7
        elif curious:
            tilt = 0.14 + 0.035 * wave
        elif face == "celebrate":
            y -= 4 * abs(wave)

    def head(dx=0, dy=0, side=1, turn=0):
        place(
            x + dx * cos(tilt) - dy * sin(tilt),
            y + dy * cos(tilt) + dx * sin(tilt),
            tilt + turn,
            side,
        )

    for side in (-1, 1):
        twitch = max(0, 1 - abs((t + side * 0.42) % 4.7 - 1.2) * 5)
        head(
            side * 54,
            -37,
            side,
            side * (0.25 * twitch + (0.24 if asleep or gentle else 0)),
        )
        path("M-29 -6 Q-5 -42 25 -53 Q43 -60 39 -22 Q37 8 23 28 Z", FUR, 4)
        path("M-3 -20 Q14 -43 27 -46 Q35 -44 30 -19 L22 7 Z", PEACH)
        path("M-1 -15 L9 -29 L10 -22 L22 -26 L19 -13 L27 -12 L19 0 Z", MILK)
    head()
    path(
        "M-80 -9 Q-64 -63 0 -63 Q66 -63 80 -9 L93 13 L86 12 L96 26 L86 26 Q78 64 0 68 Q-74 67 -87 28 L-96 28 L-86 14 L-92 15 Z",
        "#b66f3b",
        4,
    )
    path(
        "M-82 22 Q-55 16 -28 9 Q-10 -6 -5 -42 L0 -34 L7 -47 Q11 -6 28 8 Q58 15 82 21 L88 24 L79 25 Q70 59 0 66 Q-68 64 -83 28 L-88 25 Z",
        MILK,
    )
    path(
        "M-29 -57 Q-21 -34 -12 -26 L-13 -47 L-7 -39 L0 -61 L8 -42 L13 -47 L13 -28 Q27 -43 29 -57 Q3 -66 -29 -57",
        "#58301e",
    )
    for side in (-1, 1):
        head(0, 0, side)
        path("M69 -29 L46 -16 Q62 -18 75 -16 Z M78 -9 L56 0 L84 3 Z", "#63331f")
        path("M41 28 Q63 24 82 31 M43 34 Q62 35 74 42", None, 1.6, "#ab6948")
        oval(53, 19, 11, 4, "#ffba98")
        path("M18 -27 Q25 -20 45 -18" if gentle else "M19 -19 Q30 -30 45 -23", None, 3)
        blink = max(0, 1 - abs(t % 3.8 - 2.1) * 7, 1 - abs(t % 7.6 - 2.45) * 9)
        if happy or asleep or blink > 0.8:
            path("M17 7 Q32 -9 48 6" if happy else "M16 2 Q32 17 49 2", None, 4)
        else:
            h = 1 - blink
            oval(32, 3, 17, 17 * h, INK)
            oval(32, 4, 14, 14 * h, "#f7b855")
            u = 31 + side * gaze[0] * 3
            v = 2 + gaze[1] * 3
            oval(u, v, 11, 13 * h, "#27191b")
            oval(u - 4 * side, v - 6 * h, 3.8, 4 * h, "#fffdf5")
            oval(u + 5 * side, v + 4 * h, 1.6, 1.6 * h, MILK)
    head()
    if happy:
        path("M-10 34 Q0 58 10 34 Z", PEACH, 2)
    path("M-10 22 Q0 15 10 22 Q10 25 0 31 Q-10 26 -10 22Z", PEACH, 2.7)
    if curious and not happy:
        oval(0, 37, 4, 5, INK)
    elif gentle and not happy:
        path("M-11 37 Q0 31 11 37", None, 3)
    else:
        path("M0 30 C-1 39 -17 41 -21 33 M0 30 C1 39 17 41 21 33", None, 3)
    for side in (-1, 1):
        raised = happy and side == 1
        place(
            110 + side * 42 + (side * 13 * cos(stride) if walking else 0),
            207
            - lift
            - (32 * enthusiasm if raised else 0)
            - (max(0, side * sin(stride)) * 16 if walking else 0),
            0.28 * sin(15 * pet_age) if raised else 0,
        )
        path("M-30 4 C-27 -29 27 -31 30 4 Q31 21 0 20 Q-30 21 -30 4 Z", MILK, 4)
        if raised:
            oval(0, 6, 10, 7, PEACH)
            for i in (-1, 0, 1):
                oval(i * 13, -6 + abs(i) * 3, 4, 5, PEACH)
        else:
            path("M-10 18 Q-13 12 -9 6 M9 19 Q6 12 10 6", None, 2)
    if happy:
        place(194, 71 - 28 * pet_age, 0.2, z=0.85 + 0.15 * sin(10 * t))
        path("M0 15 C-36 -5 -9 -24 0 -9 C10 -24 35 -4 0 15 Z", "#ff7667", 3)
    elif asleep:
        for i in range(2):
            place(161 + i * 24, 48 - 19 * i + wave * 3, -0.12, z=0.8 + i * 0.25)
            path("M-9 -9 L9 -9 L-9 9 L9 9", None, 7, MILK)
            path("M-9 -9 L9 -9 L-9 9 L9 9", None, 3)
    elif face == "thinking":
        for i in range(3):
            place(168 + 18 * i, 36 + 4 * sin(t * 6 - i))
            oval(0, 0, 7, 7, INK)
            oval(0, 0, 5, 5, MILK)
    elif face in ("celebrate", "warm"):
        for i in range(3):
            place(174 + i * 20, 36 + 10 * sin(t * 4 + i), z=0.8 + 0.18 * sin(t * 6 + i))
            path("M0 -12 Q2 -2 9 0 Q2 2 0 12 Q-2 2 -9 0 Q-2 -2 0 -12Z", "#ffcb59", 2)
    d.flush()
    if walking > 0:
        return image.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    return image
