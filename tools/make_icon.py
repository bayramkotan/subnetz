"""Draw the icon: one connector with four solid and four striped contacts."""
import pathlib

from PIL import Image, ImageDraw

ROOT = pathlib.Path(__file__).resolve().parents[1]
S = 1024
im = Image.new("RGBA", (S, S))
d = ImageDraw.Draw(im)
d.rounded_rectangle((40, 40, 984, 984), 150, "#14232F")
d.polygon([(130, 330), (350, 330), (350, 210), (674, 210), (674, 330), (894, 330), (894, 830), (130, 830)], fill="#E9EDF0")
for i, on in enumerate((1, 0, 1, 1, 0, 1, 0, 1)):
    x, y = 176 + i * 86, 400 if on else 640
    if i < 4:
        d.rectangle((x, y, x + 56, 770), fill="#D9560B")
    else:
        bar = Image.new("RGBA", (56, 770 - y), "white")
        b = ImageDraw.Draw(bar)
        for k in range(-60, 500, 44):
            b.line((-10, k + 66, 66, k), fill="#1C62B7", width=20)
        b.rectangle((0, 0, 55, 769 - y), outline="#1C62B7", width=5)
        im.paste(bar, (x, y))
d.rectangle((504, 150, 520, 890), fill="#14232F")
im = im.resize((512, 512), Image.LANCZOS)
im.save(ROOT / "src/subnetz/icon.png")
im.save(ROOT / "packaging/icon.png")
im.save(ROOT / "packaging/icon.ico", sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])
