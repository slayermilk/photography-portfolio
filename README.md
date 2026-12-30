# Photography portfolio

The portfolio of Mufazzal Mohammed, photographer and videographer in Abu Dhabi. It is a plain HTML, CSS and JavaScript site, so any static host can serve it.

## Change the site

All text, photo order and contact details are in `content.json`. After any change, run:

```powershell
python build.py
```

This needs Python and ffmpeg. It rewrites the HTML pages, so don't edit those by hand.

## Add photos and videos

1. Put the full-size file in `originals/`, keeping its name. That folder is not uploaded.
2. If `content.json` doesn't list it yet, add it under `photos` and to a row in a category, or under `films`.
3. Run `python build.py`.

The build makes web-sized copies without camera or location data. Files that are listed but missing are skipped, and the build prints their names. A video can have a `still`: the second of the video to show before it plays.

The video behind the opening sentence is `hero_video` in `content.json`. The build removes its sound and smooths the loop. How dark it looks is the `opacity` under `.hero::after` in `assets/style.css`.

For a portrait on the About page, save it as `originals/portrait.jpg`.

## Resume

The Download button on the Resume page serves `resume/Mufazzal Mohammed Resume.pdf`. Replace that file, keeping its name, to update it.

## Turn on WhatsApp and Instagram

Fill in `whatsapp` (full number with country code) and `instagram` (your handle) in `content.json`, then build. The links appear at the bottom of every page.

## Logo

Finished files are in `logo/final/`, in black and in white. `logo/build_logo.py` draws them.
