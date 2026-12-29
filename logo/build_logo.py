"""Builds the final MM "Double Exposure" logo: SVG masters, PNGs, favicon, preview sheet.

Needs Chrome (renders PNGs) and ffmpeg (downsizes icons). Run: python logo/build_logo.py
"""
import struct
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).parent
OUT = ROOT / "final"
OUT.mkdir(exist_ok=True)
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
INK, PAPER = "#0C0C0D", "#F7F7F4"


def path(d, x=0, y=0, k=1.0):
    """Place path data (absolute M/L/H/V/A/Z, space separated) at x,y scaled by k."""
    out, tok, i = [], d.split(), 0
    f = lambda n: f"{round(n, 3):g}"
    while i < len(tok):
        c = tok[i]
        i += 1
        n = {"M": 2, "L": 2, "H": 1, "V": 1, "A": 7, "Z": 0}[c]
        a = [float(v) for v in tok[i:i + n]]
        i += n
        if c in "ML":
            a = [a[0] * k + x, a[1] * k + y]
        elif c == "H":
            a = [a[0] * k + x]
        elif c == "V":
            a = [a[0] * k + y]
        elif c == "A":
            a = [a[0] * k, a[1] * k, *a[2:5], a[5] * k + x, a[6] * k + y]
        out.append(c + " ".join(f(v) for v in a))
    return "".join(out)


# --- The mark. Grid: 6 columns of 26, 2 rows of 50. Overlaps are already resolved
# into separate shapes, so it prints, cuts and engraves correctly.
MARK_W, MARK_H = 156, 100
MARK = ("M 0 0 L 26 0 L 52 50 L 52 100 L 26 50 L 26 100 L 0 100 Z "        # left M
        "M 156 0 L 130 0 L 104 50 L 104 100 L 130 50 L 130 100 L 156 100 Z "  # right M
        "M 52 0 L 78 0 L 52 50 Z M 104 0 L 78 0 L 104 50 Z "                # flipped stems
        "M 78 50 L 104 100 L 52 100 Z")                                    # the peak

# --- The name, cap height 100. glyph: (width, path)
GLYPHS = {
    "M": (90, "M 0 100 V 0 H 13 L 45 62 L 77 0 H 90 V 100 H 77 V 29 L 45 91 L 13 29 V 100 Z"),
    "U": (74, "M 0 0 H 13 V 64 A 24 24 0 0 0 61 64 V 0 H 74 V 64 A 37 37 0 0 1 0 64 Z"),
    "F": (56, "M 0 0 H 56 V 12 H 13 V 45 H 50 V 57 H 13 V 100 H 0 Z"),
    "A": (84, "M 0 100 L 35 0 H 49 L 84 100 H 70 L 61.6 76 H 22.4 L 14 100 Z M 42 20 L 26.6 64 H 57.4 Z"),
    "Z": (68, "M 0 0 H 68 V 11 L 17 88 H 68 V 100 H 0 V 89 L 51 12 H 0 Z"),
    "L": (52, "M 0 0 H 13 V 88 H 52 V 100 H 0 Z"),
    "O": (102, "M 0 50 A 51 51 0 1 1 102 50 A 51 51 0 1 1 0 50 Z M 13 50 A 38 38 0 1 0 89 50 A 38 38 0 1 0 13 50 Z"),
    "H": (76, "M 0 0 H 13 V 44 H 63 V 0 H 76 V 100 H 63 V 56 H 13 V 100 H 0 Z"),
    "E": (56, "M 0 0 H 56 V 12 H 13 V 44 H 50 V 56 H 13 V 88 H 56 V 100 H 0 Z"),
    "D": (79, "M 0 0 H 29 A 50 50 0 0 1 29 100 H 0 Z M 13 12 V 88 H 29 A 38 38 0 0 0 29 12 Z"),
}
KERN = {"FA": -20, "AZ": -9, "ZZ": -5, "ZA": -9, "AL": -8, "HA": -8, "AM": -8, "MO": -6, "OH": -6}


def word(text, x, y, cap, track=26):
    """Return (path data, width)."""
    k = cap / 100
    base = sum(GLYPHS[c][0] for c in text) + sum(KERN.get(text[i:i + 2], 0) for i in range(len(text) - 1))
    cx, d = 0, ""
    for i, c in enumerate(text):
        d += path(GLYPHS[c][1], x + cx * k, y, k)
        cx += GLYPHS[c][0] + track + KERN.get(text[i:i + 2], 0)
    return d, (base + track * (len(text) - 1)) * k


def horizontal():
    x, cap = MARK_W + 32, 37
    _, w = word("MOHAMMED", 0, 0, cap)
    a, _ = word("MUFAZZAL", x, 0, cap)
    b, _ = word("MOHAMMED", x, 100 - cap, cap)
    return x + w, 100.5, path(MARK) + a + b


def stacked():
    cap, gap = 15, 15 * .75
    _, w1 = word("MUFAZZAL", 0, 0, cap, 34)
    _, w2 = word("MOHAMMED", 0, 0, cap, 34)
    W = w1 + w2 + gap * 1.2
    a, _ = word("MUFAZZAL", 0, 128, cap, 34)
    b, _ = word("MOHAMMED", W - w2, 128, cap, 34)
    return W, 143.5, path(MARK, (W - MARK_W) / 2, 0) + a + b


def wordmark():
    a, w1 = word("MUFAZZAL", 0, 1, 100, 34)
    b, w2 = word("MOHAMMED", w1 + 90, 1, 100, 34)
    return w1 + 90 + w2, 102, a + b


def svg(W, H, d, color, bg=None):
    rect = f'<rect width="{W:g}" height="{H:g}" fill="{bg}"/>' if bg else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {round(W, 2):g} {H:g}" role="img" '
            f'aria-label="Mufazzal Mohammed">{rect}<path fill="{color}" fill-rule="evenodd" d="{d}"/></svg>')


def shot(html, png, w, h, tmp):
    page = Path(tmp) / "page.html"
    page.write_text(html, encoding="utf-8")
    png.unlink(missing_ok=True)
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", f"--user-data-dir={tmp}/profile",
                    "--hide-scrollbars", "--default-background-color=00000000", f"--window-size={w},{h}",
                    f"--screenshot={png}", page.as_uri()], check=True, capture_output=True)
    assert png.exists(), png


def main():
    variants = {"mark": (MARK_W, MARK_H, path(MARK)), "horizontal": horizontal(),
                "stacked": stacked(), "wordmark": wordmark()}
    art = {}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        for name, (W, H, d) in variants.items():
            for tone, color in (("black", INK), ("white", PAPER)):
                s = art[name, tone] = svg(W, H, d, color)
                (OUT / f"mm-{name}-{tone}.svg").write_text(s, encoding="utf-8")
                h = round(2400 * H / W)
                shot(f"<style>*{{margin:0}}svg{{display:block;width:2400px;height:{h}px}}</style>{s}",
                     OUT / f"mm-{name}-{tone}.png", 2400, h, tmp)

        # Square icon: white mark on a black tile, so it shows on any browser theme.
        tile = lambda k: svg(128, 128, path(MARK, 64 - 78 * k, 64 - 50 * k, k), PAPER, INK)
        (OUT / "favicon.svg").write_text(tile(.72), encoding="utf-8")
        big = OUT / "icon-1024.png"
        shot(f"<style>*{{margin:0}}svg{{display:block;width:1024px}}</style>{tile(.56)}", big, 1024, 1024, tmp)
        fav = Path(tmp) / "fav.png"
        shot(f"<style>*{{margin:0}}svg{{display:block;width:1024px}}</style>{tile(.72)}", fav, 1024, 1024, tmp)

        def resize(src, dst, n):
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-vf",
                            f"scale={n}:{n}:flags=area", str(dst)], check=True)
        resize(big, OUT / "apple-touch-icon.png", 180)
        fav16 = Path(tmp) / "fav16.png"  # larger mark, edges on whole pixels at 16px
        shot(f"<style>*{{margin:0}}svg{{display:block;width:1024px}}</style>{tile(.8)}", fav16, 1024, 1024, tmp)
        images = []
        for n in (16, 32, 48):
            resize(fav16 if n == 16 else fav, Path(tmp) / f"{n}.png", n)
            images.append((n, (Path(tmp) / f"{n}.png").read_bytes()))
        ico, offset = struct.pack("<HHH", 0, 1, len(images)), 6 + 16 * len(images)
        for n, b in images:
            ico += struct.pack("<BBBBHHII", n, n, 0, 0, 1, 32, len(b), offset)
            offset += len(b)
        (OUT / "favicon.ico").write_bytes(ico + b"".join(b for _, b in images))

        cell = lambda n, t, w: f'<div class="{t}"><span style="width:{w}">{art[n, t]}</span></div>'
        rows = "".join(cell(n, t, w) for n, w in (("mark", "46%"), ("horizontal", "72%"), ("stacked", "62%"),
                                                  ("wordmark", "80%")) for t in ("black", "white"))
        sizes = "".join(f'<span style="width:{w}px">{art["mark", "black"]}</span>' for w in (120, 64, 40, 24, 16))
        icons = "".join(f'<span style="width:{w}px">{tile(.72)}</span>' for w in (64, 32, 16))
        shot(f"""<!DOCTYPE html><meta charset="utf-8"><style>*{{box-sizing:border-box;margin:0}}
body{{background:{PAPER};display:grid;grid-template-columns:1fr 1fr}}svg{{display:block;width:100%}}
div{{height:300px;display:grid;place-items:center}}.white{{background:{INK}}}
.sizes{{grid-column:1/-1;height:160px;display:flex;justify-content:center;gap:44px;border-top:1px solid {INK}}}
</style>{rows}<div class="sizes">{sizes}{icons}</div>""", ROOT / "final-preview.png", 1440, 1360, tmp)


main()
