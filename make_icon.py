"""Erzeugt icon.png und icon.ico: ein Blatt, auf dem aus einem alten Namen ein neuer wird."""
from PIL import Image, ImageDraw

S, N = 4, 1024
BLUE, DARK, LIGHT, WHITE = (0, 120, 212, 255), (16, 62, 117, 255), (190, 225, 250, 255), (255, 255, 255, 255)
img = Image.new("RGBA", (N * S, N * S))
d = ImageDraw.Draw(img)


def box(x0, y0, x1, y1, r, fill):
    d.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], r * S, fill=fill)


def poly(*pts, fill):
    d.polygon([(x * S, y * S) for x, y in pts], fill=fill)


box(130, 50, 894, 974, 96, DARK)
box(190, 110, 834, 914, 44, WHITE)
box(262, 200, 762, 330, 40, LIGHT)      # alter Name
box(230, 248, 794, 282, 17, DARK)       # durchgestrichen
box(478, 400, 546, 520, 14, BLUE)       # Pfeil
poly((400, 505), (624, 505), (512, 620), fill=BLUE)
box(262, 690, 762, 820, 40, BLUE)       # neuer Name
img = img.resize((N, N), Image.LANCZOS)
img.resize((256, 256), Image.LANCZOS).save("icon.png", optimize=True)
img.save("icon.ico", sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])
