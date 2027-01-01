"""Builds the website from content.json.

    python build.py

Put full-size photos and films in originals/. New files are converted to web sizes in
img/ and film/, then every HTML page is rewritten. Anything listed in content.json that
has no file yet is left off the site, and so are categories and pages with nothing in them.
Needs ffmpeg. The originals folder is never uploaded.
"""
import html
import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).parent
ORIG, IMG, FILM = ROOT / "originals", ROOT / "img", ROOT / "film"
SIZES = (640, 1280, 2200)  # longest edge, in pixels
C = json.loads((ROOT / "content.json").read_text(encoding="utf-8"))
MANIFEST = IMG / "manifest.json"
e = html.escape


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", Path(name).stem.lower()).strip("-")


def run(*args):
    return subprocess.run(args, check=True, capture_output=True, text=True).stdout


def dims(path):
    w, h = run("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
               "stream=width,height", "-of", "csv=p=0:s=x", str(path)).strip().split("x")[:2]
    return int(w), int(h)


def convert_photo(name):
    """Three WebP sizes, without camera or location data. ffmpeg applies the camera rotation."""
    src, s = ORIG / name, slug(name)
    outs = [IMG / f"{s}-{n}.webp" for n in SIZES]
    if any(not o.exists() or o.stat().st_mtime < src.stat().st_mtime for o in outs):
        cmd = ["ffmpeg", "-y", "-v", "error", "-threads", "2", "-i", str(src)]
        for n, o in zip(SIZES, outs):
            cmd += ["-map", "0:v:0", "-map_metadata", "-1", "-frames:v", "1", "-vf",
                    f"scale='min({n},iw)':'min({n},ih)':force_original_aspect_ratio=decrease:flags=lanczos,"
                    "format=yuv420p", "-c:v", "libwebp", "-quality", "82", str(o)]
        run(*cmd)
    return name, {n: dims(o) for n, o in zip(map(str, SIZES), outs)}


def convert_film(name):
    src, s = ORIG / name, slug(name)
    still = next(f.get("still", 1) for f in C["films"] if f["file"] == name)  # seconds in
    out, poster = FILM / f"{s}.mp4", FILM / f"{s}.webp"
    if not out.exists() or out.stat().st_mtime < src.stat().st_mtime:
        run("ffmpeg", "-y", "-v", "error", "-i", str(src), "-map_metadata", "-1", "-vf",
            "scale='min(1280,iw)':'min(1280,ih)':force_original_aspect_ratio=decrease:force_divisible_by=2",
            "-c:v", "libx264", "-crf", "23", "-preset", "medium", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(out))
        run("ffmpeg", "-y", "-v", "error", "-ss", str(still), "-i", str(out), "-frames:v", "1",
            "-c:v", "libwebp", "-quality", "80", str(poster))
    return name, dims(out)


def convert_hero(name):
    """The silent video behind the opening sentence. Its last second fades into its first, so the loop has no jump."""
    src, out = ORIG / name, FILM / "hero.mp4"
    if not out.exists() or out.stat().st_mtime < src.stat().st_mtime:
        length = float(run("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=duration",
                           "-of", "csv=p=0", str(src)).split()[0])
        run("ffmpeg", "-y", "-v", "error", "-i", str(src), "-map_metadata", "-1", "-filter_complex",
            "[0:v:0]fps=24,scale=1600:-2,format=yuv420p,split[a][b];[a]trim=start=1,setpts=PTS-STARTPTS[main];"
            "[b]trim=end=1,setpts=PTS-STARTPTS[head];"
            f"[main][head]xfade=transition=fade:duration=1:offset={length - 2.05:.3f}[v]",
            "-map", "[v]", "-an", "-c:v", "libx264", "-crf", "28", "-preset", "slow", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", str(out))
        run("ffmpeg", "-y", "-v", "error", "-i", str(out), "-frames:v", "1", "-c:v", "libwebp",
            "-quality", "70", str(FILM / "hero.webp"))


def media():
    IMG.mkdir(exist_ok=True)
    data = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {"photos": {}, "films": {}}
    photos = [n for n in [*C["photos"], C["portrait"]] if (ORIG / n).exists()]
    films = [f["file"] for f in C["films"] if (ORIG / f["file"]).exists()]
    FILM.mkdir(exist_ok=True)
    if (ORIG / C["hero_video"]).exists():
        convert_hero(C["hero_video"])
    with ThreadPoolExecutor(4) as pool:
        data["photos"].update(pool.map(convert_photo, photos))
    data["films"].update(map(convert_film, films))
    wanted = {*C["photos"], C["portrait"]}
    data["photos"] = {k: v for k, v in data["photos"].items() if k in wanted}
    MANIFEST.write_text(json.dumps(data, indent=1), encoding="utf-8")
    if ORIG.exists():
        known = wanted | {C["hero_video"]} | {f["file"] for f in C["films"]}
        for p in sorted(ORIG.iterdir()):
            if p.name not in known:
                print("Not used (add it to content.json):", p.name)
    for n in [*C["photos"], *(f["file"] for f in C["films"])]:
        if n not in data["photos"] and n not in data["films"]:
            print("Waiting for:", n)
    return data


M = media()
PHOTOS, FILMS = M["photos"], [f for f in C["films"] if f["file"] in M["films"]]


def ratio(name):
    w, h = PHOTOS[name]["2200"]
    return w / h


def picture(name, sizes, eager=False, alt=None):
    s, d = slug(name), PHOTOS[name]
    srcset = ", ".join(f"img/{s}-{n}.webp {wh[0]}w" for n, wh in d.items())
    w, h = d["1280"]
    load = 'fetchpriority="high"' if eager else 'loading="lazy"'
    alt = C["photos"][name]["alt"] if alt is None else alt
    return (f'<img src="img/{s}-1280.webp" srcset="{srcset}" sizes="{sizes}" width="{w}" height="{h}" '
            f'alt="{e(alt)}" {load} decoding="async">')


def photo_rows(rows, eager_first=False):
    """Rows whose photos share one height. Nothing is cropped on wide screens."""
    out = ""
    for i, row in enumerate(rows):
        row = [n for n in row if n in PHOTOS]
        if not row:
            continue
        total = sum(map(ratio, row))
        tall = len(row) > 1 and all(ratio(n) < 1 for n in row)
        figs = ""
        for n in row:
            sizes = f"(max-width: 700px) {'50vw' if tall else '100vw'}, {round(92 * ratio(n) / total)}vw"
            figs += (f'<figure style="--r:{ratio(n):.4f}"><a href="img/{slug(n)}-2200.webp" data-view>'
                     f'{picture(n, sizes, eager_first and i == 0)}</a></figure>')
        # A lone upright photo would fill the screen, so its row is narrowed.
        solo = " row-solo" if len(row) == 1 and total < 1 else ""
        out += f'<div class="row{" row-tall" if tall else ""}{solo}">{figs}</div>\n'
    return out


CATS = [c for c in C["categories"] if any(n in PHOTOS for r in c["rows"] for n in r)]
PAGES = [("photo.html", "Photo"), *([("video.html", "Video")] if FILMS else []),
         ("clients.html", "Clients"), ("about.html", "About"), ("resume.html", "Resume"),
         ("contact.html", "Contact")]
MARK = ("M0 0L26 0L52 50L52 100L26 50L26 100L0 100ZM156 0L130 0L104 50L104 100L130 50L130 100L156 100Z"
        "M52 0L78 0L52 50ZM104 0L78 0L104 50ZM78 50L104 100L52 100Z")
CURSOR = '<span class="cursor" aria-hidden="true"></span>'


def contacts():
    links = [(f'mailto:{C["email"]}', "Email")]
    if C["whatsapp"]:
        links.append(("https://wa.me/" + re.sub(r"\D", "", C["whatsapp"]), "WhatsApp"))
    if C["instagram"]:
        links.append(("https://instagram.com/" + C["instagram"].lstrip("@"), "Instagram"))
    return links


def link_list():
    return "".join(f'<li><a href="{e(u)}">{t}</a></li>' for u, t in contacts())


def contact_form():
    """Sends to Web3Forms, which emails it on. Without a form_key it opens a ready-written email instead."""
    key = C["form_key"]
    send = (f'action="https://api.web3forms.com/submit" method="post"><input type="hidden" name="access_key" value="{e(key)}">'
            if key else f'action="mailto:{e(C["email"])}" method="post" enctype="text/plain">')
    kinds = "".join(f'<label><input type="radio" name="Looking for" value="{k}" required><span>{k}</span></label>'
                    for k in ("Photo", "Video", "Photo and video"))
    return f"""<form class="contact" data-email="{e(C['email'])}" {send}
<input type="hidden" name="subject" value="New enquiry from your website">
<input type="checkbox" name="botcheck" class="trap" tabindex="-1" autocomplete="off" aria-hidden="true">
<label>Your name<input name="name" autocomplete="name" maxlength="100" required></label>
<label>Your email<input type="email" name="email" autocomplete="email" maxlength="200" required></label>
<fieldset><legend>What are you looking for?</legend><div class="choices">{kinds}</div></fieldset>
<label>When and where <small>Optional</small><input name="When and where" maxlength="200"></label>
<label>About the project<textarea name="message" rows="5" maxlength="5000" required></textarea></label>
<button class="print send">Send message</button>
<p class="sent" role="status"></p>
</form>"""


def page(file, title, desc, body, viewer=False):
    touch = "" if file == "contact.html" else f'<a class="mail" href="contact.html">Get in touch{CURSOR}</a>\n'
    nav = "".join(f'<li><a href="{f}"{" aria-current=page" if f == file else ""}>{t}</a></li>' for f, t in PAGES)
    dialog = """<dialog class="viewer" aria-label="Photo viewer">
<figure><img alt=""></figure>
<p class="count" aria-live="polite"></p>
<div class="viewer-nav"><button type="button" data-step="-1" aria-label="Previous photo">&larr;</button><button type="button" data-step="1" aria-label="Next photo">&rarr;</button></div>
<button type="button" class="close">Close</button>
</dialog>""" if viewer else ""
    (ROOT / file).write_text(f"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:type" content="website">
<meta name="theme-color" content="#0C0C0D">
<link rel="icon" href="logo/final/favicon.ico" sizes="32x32">
<link rel="icon" href="logo/final/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="logo/final/apple-touch-icon.png">
<script>try{{if(localStorage.theme==="light")document.documentElement.dataset.theme="light"}}catch(e){{}}
if(!matchMedia("(prefers-reduced-motion: reduce)").matches)document.documentElement.classList.add("motion")</script>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@100..125,400..800&amp;display=swap">
<link rel="stylesheet" href="assets/style.css">
<script src="assets/site.js" defer></script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="top">
<a class="mark" href="index.html" aria-label="{e(C['name'])}, home"><svg viewBox="0 0 156 100" aria-hidden="true"><path d="{MARK}"/></svg></a>
<nav aria-label="Main"><ul>{nav}</ul></nav>
<button type="button" class="theme" aria-label="Switch to light mode"><span aria-hidden="true"></span></button>
</header>
<main id="main">
{body}
</main>
<footer>
{touch}<div><p>{e(C['name'])}<br>Photographer and videographer, {e(C['city'])}</p>
<ul>{link_list()}</ul>
<p class="address">{e(C['email'])}</p></div>
</footer>
<button type="button" class="to-top" aria-label="Back to top"><svg viewBox="0 0 52 52" aria-hidden="true"><circle cx="26" cy="26" r="24.5"/><circle class="done" cx="26" cy="26" r="24.5" pathLength="100"/><path d="M26 18L35 34L17 34Z"/></svg></button>
{dialog}
</body>
</html>
""", encoding="utf-8", newline="\n")


def client_rows(tag="h3"):
    return "".join(f'<li><{tag}>{e(c["name"])}</{tag}><p>{e(c["text"])}</p><span>{e(c["type"])}</span></li>'
                   for c in C["clients"])


def film_block(f):
    w, h = M["films"][f["file"]]
    s = slug(f["file"])
    return (f'<figure style="--r:{w / h:.4f}"><video controls playsinline preload="none" width="{w}" height="{h}" '
            f'poster="film/{s}.webp" src="film/{s}.mp4" aria-label="Video: {e(f["title"])}"></video>'
            f'<figcaption>{e(f["title"])}</figcaption></figure>')


def main():
    who = f"{C['name']}, photographer and videographer in {C['city']}"
    films = (f'<section class="films"><h2>Video</h2><div class="row">{"".join(map(film_block, FILMS))}</div>'
             '</section>') if FILMS else ""
    hero = pause = ""
    if (FILM / "hero.mp4").exists():
        hero = ('<video class="hero-video" src="film/hero.mp4" poster="film/hero.webp" muted loop playsinline '
                'preload="none" aria-hidden="true" tabindex="-1"></video>')
        pause = '<button type="button" class="pause" hidden>Pause video</button>'
    page("index.html", who, f"Motorsport, sport, food and brand photography and video by {C['name']}, based in {C['city']}.", f"""
<section class="hero">
{hero}
<h1>I'm {e(C['name'])}, <em>a photographer and videographer</em> based in {e(C['city'])}.{CURSOR}</h1>
<p class="hero-links"><a href="#work">See the work</a><a href="contact.html">Get in touch</a></p>
{pause}
</section>
<section class="work" id="work"><h2>Selected work</h2>
{photo_rows(C['home'], True)}
<p class="more"><a href="photo.html">See all photography</a></p></section>
{films}
<section class="clients"><h2>Worked with</h2><ul>{client_rows()}</ul></section>""", True)

    jump = "".join(f'<li><a href="#{c["id"]}">{e(c["name"])}</a></li>' for c in CATS)
    sections = "".join(f'<section id="{c["id"]}"><h2>{e(c["name"])}</h2>{photo_rows(c["rows"], i == 0)}</section>'
                       for i, c in enumerate(CATS))
    page("photo.html", f"Photography by {C['name']}", f"Photographs by {C['name']}: " +
         ", ".join(c["name"].lower() for c in CATS) + ".",
         f'<div class="page-head"><h1>Photography</h1><ul class="jump">{jump}</ul></div>{sections}', True)

    if FILMS:
        page("video.html", f"Video by {C['name']}", f"Short videos by {C['name']}, {C['city']}.",
             f'<div class="page-head"><h1>Video</h1></div><section class="films"><div class="row">'
             f'{"".join(map(film_block, FILMS))}</div></section>')
    else:
        (ROOT / "video.html").unlink(missing_ok=True)

    # Until originals/portrait.jpg exists, About shows one of the photographs instead.
    half = "(max-width: 700px) 100vw, 50vw"
    face = (picture(C["portrait"], half, True, f"Portrait of {C['name']}") if C["portrait"] in PHOTOS
            else picture(C["about_photo"], half, True))
    text = "".join(f"<p>{e(p)}</p>" for p in C["about"])
    page("about.html", f"About {C['name']}", C["about"][0], f"""
<div class="about"><div class="portrait">{face}</div>
<div class="about-text"><h1>About</h1>{text}<p class="more"><a href="resume.html">Read my resume</a></p>
<h2>Worked with</h2><ul class="names">{"".join(f'<li>{e(c["name"])}</li>' for c in C["clients"])}</ul></div></div>""")

    page("clients.html", f"Clients of {C['name']}", "Brands, events and teams " + C["name"] + " has worked with.",
         f'<div class="page-head"><h1>Clients</h1></div><section class="clients"><ul>{client_rows("h2")}</ul></section>')

    r = C["resume"]
    pdf = f"resume/{C['name']} Resume.pdf"
    get = (f'<a class="print" href="{e(pdf.replace(" ", "%20"))}" download>Download resume</a>' if (ROOT / pdf).exists()
           else '<button type="button" class="print">Print or save as PDF</button>')
    page("resume.html", f"{C['name']}, resume", r["summary"], f"""
<div class="page-head resume-head"><h1>Resume</h1>{get}</div>
<div class="resume"><p class="print-only"><strong>{e(C['name'])}</strong><br>{e(C['city'])}, {e(C['email'])}</p>
<p class="lead">{e(r['summary'])}</p>
<section class="clients"><h2>Experience</h2><ul>{client_rows()}</ul></section>
<section class="facts"><dl>
<div><dt>Skills</dt><dd>{e(', '.join(r['skills']))}</dd></div>
<div><dt>Tools</dt><dd>{e(', '.join(r['tools']))}</dd></div>
<div><dt>Equipment</dt><dd>{e(', '.join(r['equipment']))}</dd></div>
<div><dt>Education</dt><dd>{e(r['education'])}</dd></div>
</dl></section></div>""")
    page("contact.html", f"Contact {C['name']}", f"Get in touch with {C['name']} about a photo or video project.",
         f'<div class="page-head"><h1>Get in touch</h1></div><section>{contact_form()}</section>')
    print(f"Built {len(PAGES) + 1} pages, {len(PHOTOS)} photos, {len(FILMS)} films.")


main()
