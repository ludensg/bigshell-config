#!/usr/bin/env python3
"""Build the Big Shell Plymouth theme (images + script) into splash/bigshell/.

Run on a dev machine with Pillow and the two OFL fonts (Share Tech Mono, Nova Square):
    python3 splash/build.py FONTDIR
The output is committed, so Big Shell itself needs neither Pillow nor the fonts.
Everything is drawn here from scratch: hex lattice, molecules, strut map, lettering.
"""
import math
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONTS = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
OUT = Path(__file__).resolve().parent / "bigshell"
OUT.mkdir(exist_ok=True)
W, H = 1920, 1080          # reference canvas; the script scales to the real screen
SS = 4                     # supersampling for smooth circles and lines

INK = "#0b0e0d"
DIM = "#4a5650"
SAGE = "#8fb39a"
SAGE_HI = "#c3dcce"
TEXT_HI = "#e8eee9"
CYAN = "#7fe6e6"
RED = "#d8342c"

mono = lambda s: ImageFont.truetype(str(FONTS / "ShareTechMono-Regular.ttf"), s)
disp = lambda s: ImageFont.truetype(str(FONTS / "NovaSquare.ttf"), s)


def rgba(hexc, a=255):
    hexc = hexc.lstrip("#")
    return tuple(int(hexc[i:i + 2], 16) for i in (0, 2, 4)) + (a,)


def save(img, name):
    img.save(OUT / name, optimize=True)


def text_img(txt, font, colour, underline=False, pad=4):
    box = font.getbbox(txt)
    w, h = box[2] + pad * 2, box[3] + pad * 2 + (6 if underline else 0)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.text((pad, pad), txt, font=font, fill=colour)
    if underline:
        y = box[3] + pad + 3
        d.line([(pad, y), (w - pad, y)], fill=colour, width=2)
    return im


# ------------------------------------------------------------ background
def background(mols=((1650, 180, 6), (1780, 860, 7), (180, 930, 5), (1450, 980, 4)), name="background.png"):
    big = Image.new("RGBA", (W * 2, H * 2), rgba(INK))
    d = ImageDraw.Draw(big)
    # faint hex lattice (pointy-top cells)
    r = 46 * 2
    dx, dy = r * math.sqrt(3), r * 1.5
    for row in range(-1, int(H * 2 / dy) + 2):
        for col in range(-1, int(W * 2 / dx) + 2):
            cx = col * dx + (dx / 2 if row % 2 else 0)
            cy = row * dy
            pts = [(cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a))) for a in range(30, 390, 60)]
            d.line(pts, fill=rgba("#16201d"), width=2)
    # a few dim red molecules drifting at the edges
    rnd = random.Random(7)
    glow = Image.new("RGBA", big.size, (0, 0, 0, 0))
    g = ImageDraw.Draw(glow)
    for (mx, my, n) in mols:
        atoms = [(mx * 2, my * 2)]
        for _ in range(n - 1):
            px, py = rnd.choice(atoms)
            a = rnd.uniform(0, math.tau)
            atoms.append((px + math.cos(a) * 70, py + math.sin(a) * 70))
        for i, (ax, ay) in enumerate(atoms[1:], 1):
            bx, by = atoms[max(0, i - 1 - rnd.randint(0, 1))]
            g.line([(ax, ay), (bx, by)], fill=rgba("#5a1a16", 150), width=5)
        for ax, ay in atoms:
            rr = rnd.choice([16, 20, 26])
            g.ellipse([ax - rr, ay - rr, ax + rr, ay + rr], fill=rgba("#7a1f19", 170))
            g.ellipse([ax - rr * .45 - 4, ay - rr * .45 - 4, ax - 2, ay - 2], fill=rgba("#a8443a", 120))
    glow = glow.filter(ImageFilter.GaussianBlur(3))
    big.alpha_composite(glow)
    # darken toward the centre so the map and title stay clean
    vign = Image.new("L", big.size, 0)
    ImageDraw.Draw(vign).ellipse([W * .25, H * .15, W * 1.65, H * 1.85], fill=200)
    vign = vign.filter(ImageFilter.GaussianBlur(220))
    shade = Image.new("RGBA", big.size, rgba(INK))
    big = Image.composite(shade, big, vign)
    save(big.resize((W, H), Image.LANCZOS).convert("RGB"), name)


# ------------------------------------------------------------ frame (rules + header)
HEAD_Y = 100
FOOT_Y = 1000


def frame():
    im = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    lw = 2 * SS
    col = rgba(DIM)
    d.line([(40 * SS, HEAD_Y * SS), (1880 * SS, HEAD_Y * SS)], fill=col, width=lw)   # header rule
    d.line([(110 * SS, (HEAD_Y - 22) * SS), (110 * SS, (HEAD_Y + 14) * SS)], fill=col, width=lw)  # tick through it
    d.line([(40 * SS, FOOT_Y * SS), (1880 * SS, FOOT_Y * SS)], fill=col, width=lw)   # footer rule
    d.line([(110 * SS, (FOOT_Y - 14) * SS), (110 * SS, FOOT_Y * SS)], fill=col, width=lw)
    d.line([(110 * SS, (HEAD_Y + 14) * SS), (110 * SS, 150 * SS)], fill=col, width=lw)  # left rail start
    save(im.resize((W, H), Image.LANCZOS), "frame.png")
    for name, txt in (("head-boot.png", "NODE ACCESS/BIGSHELL"), ("head-down.png", "NODE SHUTDOWN/BIGSHELL")):
        save(text_img(txt, mono(34), TEXT_HI, underline=True), name)


# ------------------------------------------------------------ strut map
C1 = (560, 410)          # Shell 1 (the machine)
C2 = (560, 760)          # Shell 2 (Balamb)
R = 140


def hexpts(c):
    return [(c[0] + R * math.cos(math.radians(a)), c[1] + R * math.sin(math.radians(a))) for a in (180, 240, 300, 0, 60, 120)]


def strut_map():
    im = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    S = lambda p: (p[0] * SS, p[1] * SS)
    col = rgba(DIM)
    gap = 18
    for c in (C1, C2):
        pts = hexpts(c)
        for i in range(6):
            a, b = pts[i], pts[(i + 1) % 6]
            L = math.dist(a, b)
            ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
            d.line([S((a[0] + ux * gap, a[1] + uy * gap)), S((b[0] - ux * gap, b[1] - uy * gap))], fill=col, width=2 * SS)
        for p in pts:   # unlit strut rings
            x, y = S(p); rr = 9 * SS
            d.ellipse([x - rr, y - rr, x + rr, y + rr], outline=col, width=2 * SS)
        x, y = S(c); rr = 11 * SS   # unlit core
        d.rectangle([x - rr, y - rr, x + rr, y + rr], outline=col, width=2 * SS)
    # bridge between the shells
    y1 = C1[1] + R * math.sin(math.radians(60)) + 26
    y2 = C2[1] - R * math.sin(math.radians(60)) - 26
    d.line([S((C1[0], y1)), S((C1[0], y2))], fill=col, width=2 * SS)
    save(im.resize((W, H), Image.LANCZOS), "map.png")

    # lit pieces, positioned by the script at each node
    def lit(name, colour, square=False, size=11):
        n = 64 * SS
        g = Image.new("RGBA", (n, n), (0, 0, 0, 0))
        gd = ImageDraw.Draw(g)
        c = n / 2; rr = size * SS
        glow_r = rr * 2.6
        gd.ellipse([c - glow_r, c - glow_r, c + glow_r, c + glow_r], fill=rgba(colour, 70))
        g = g.filter(ImageFilter.GaussianBlur(5 * SS))
        gd = ImageDraw.Draw(g)
        if square:
            gd.rectangle([c - rr, c - rr, c + rr, c + rr], fill=rgba(colour))
        else:
            gd.ellipse([c - rr, c - rr, c + rr, c + rr], fill=rgba(colour))
        save(g.resize((64, 64), Image.LANCZOS), name)
    lit("strut.png", SAGE_HI)
    lit("core.png", CYAN, square=True, size=10)
    lit("alert.png", RED)

    for name, txt in (("lbl-host.png", "HOST"), ("lbl-balamb.png", "BALAMB")):
        save(text_img(txt, mono(24), SAGE), name)


# ------------------------------------------------------------ title, bar
TITLE = (820, 330)
BAR = (1010, 540)
SEGS, SEG_W, SEG_H, SEG_GAP = 30, 14, 26, 6


def title_bar():
    save(text_img("BIG SHELL", disp(132), TEXT_HI, pad=8), "title.png")
    save(text_img("AREA DATA", mono(26), DIM), "lbl-area.png")
    save(text_img("loaded", mono(26), SAGE), "lbl-loaded.png")
    for name, colour in (("seg-off.png", "#1c2422"), ("seg-on.png", "#a9b8ae")):
        save(Image.new("RGBA", (SEG_W, SEG_H), rgba(colour)), name)


# ------------------------------------------------------------ script
def script():
    nodes1 = [(round(x), round(y)) for x, y in hexpts(C1)]
    nodes2 = [(round(x), round(y)) for x, y in hexpts(C2)]
    # light order: core 1, its six struts, core 2, its six struts
    order = [("core", C1)] + [("strut", p) for p in nodes1] + [("core", C2)] + [("strut", p) for p in nodes2]
    nodes = "\n".join(f"nx[{i}] = {p[0]}; ny[{i}] = {p[1]}; nk[{i}] = {1 if k == 'core' else 0};"
                       for i, (k, p) in enumerate(order))
    tpl = (Path(__file__).resolve().parent / "bigshell.script.in").read_text()
    out = (tpl.replace("@NODES@", nodes)
              .replace("@N@", str(len(order)))
              .replace("@TX@", str(TITLE[0])).replace("@TY@", str(TITLE[1]))
              .replace("@BX@", str(BAR[0])).replace("@BY@", str(BAR[1]))
              .replace("@SEGS@", str(SEGS)).replace("@SEGSTEP@", str(SEG_W + SEG_GAP))
              .replace("@HL1@", f"{C1[0] - R - 150}, {C1[1] - 14}")
              .replace("@HL2@", f"{C2[0] - R - 150}, {C2[1] - 14}")
              .replace("@HEADY@", str(HEAD_Y)).replace("@FOOTY@", str(FOOT_Y)))
    (OUT / "bigshell.script").write_text(out)


def wallpaper():
    """Desktop wallpaper for the monitor's graphical desktop: the map lit, the name bottom right."""
    background(((1650, 200, 6), (980, 930, 6), (1180, 140, 4), (1820, 620, 4)), "_wall.png")
    wp = Image.open(OUT / "_wall.png").convert("RGBA")
    (OUT / "_wall.png").unlink()
    m = Image.open(OUT / "map.png")
    wp.alpha_composite(m, (-200, 40))                    # map nudged toward the left edge
    for img, pts in ((Image.open(OUT / "core.png"), [C1, C2]),
                     (Image.open(OUT / "strut.png"), hexpts(C1) + hexpts(C2))):
        for x, y in pts:
            wp.alpha_composite(img, (round(x) - 32 - 200, round(y) - 32 + 40))
    for name, c in (("lbl-host.png", C1), ("lbl-balamb.png", C2)):
        wp.alpha_composite(Image.open(OUT / name), (c[0] - R - 150 - 200, c[1] - 14 + 40))
    t = text_img("BIG SHELL", disp(84), "#a9b8ae", pad=8)
    wp.alpha_composite(t, (W - t.width - 90, H - t.height - 70))
    sub = text_img("NODE/BIGSHELL", mono(24), DIM)
    wp.alpha_composite(sub, (W - sub.width - 98, H - 62))
    d = ImageDraw.Draw(wp)
    d.line([(W * 0.55, H - 58), (W - 40, H - 58)], fill=rgba(DIM), width=2)
    out = Path(__file__).resolve().parent.parent / "gui" / "wallpaper.png"
    wp.convert("RGB").save(out, optimize=True)


background(); frame(); strut_map(); title_bar(); script(); wallpaper()
print("built", OUT)
