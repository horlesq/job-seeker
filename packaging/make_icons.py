"""Render the logo (app/static/brand/logo.svg + logo-small.svg) into every icon the app and the installers use.

    pip install playwright pillow && playwright install chromium
    python packaging/make_icons.py

Writes packaging/brand/ (icon.ico, icon.icns, installer bitmaps, PNGs) and app/static/brand/ (tray, favicon, web app icons).
The outputs are committed, so a normal build does not need this script.
"""
import base64
import io
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
BRAND = ROOT / 'app' / 'static' / 'brand'
OUT = ROOT / 'packaging' / 'brand'
FONT = ROOT / 'app' / 'static' / 'fonts' / 'geist-latin-wght-normal.woff2'
SMALL_UP_TO = 32   # sizes at or below this use the simplified mark


def svg_url(name):
    return 'data:image/svg+xml;base64,' + base64.b64encode((BRAND / name).read_bytes()).decode()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    font = base64.b64encode(FONT.read_bytes()).decode()
    renders = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page()

        def shot(html, w, h):
            pg.set_viewport_size({'width': w, 'height': h})
            pg.set_content(f"""<style>@font-face{{font-family:G;src:url(data:font/woff2;base64,{font}) format('woff2');font-weight:100 900}}
              html,body{{margin:0;background:transparent}}</style>{html}""")
            pg.wait_for_timeout(150)
            return Image.open(io.BytesIO(pg.screenshot(omit_background=True))).convert('RGBA')

        for size in (16, 20, 24, 32, 40, 48, 64, 128, 256, 512, 1024):
            src = svg_url('logo-small.svg' if size <= SMALL_UP_TO else 'logo.svg')
            renders[size] = shot(f'<img src="{src}" width="{size}" height="{size}" style="display:block">', size, size)
        tray = shot(f'<img src="{svg_url("logo-small.svg")}" width="64" height="64" style="display:block">', 64, 64)

        # installer side panel: the mark and the name on ink
        def panel(w, h):
            s = w / 164
            return shot(f"""<div style="width:{w}px;height:{h}px;background:#111114;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:{14*s}px">
              <img src="{svg_url('logo.svg')}" width="{int(96*s)}" height="{int(96*s)}">
              <div style="font:600 {17*s}px G;color:#fff;letter-spacing:-.01em">Job Seeker</div>
              <div style="font:400 {9.5*s}px G;color:#9a9aa5;text-align:center;line-height:1.4">Your daily job search,<br>on your computer</div></div>""", w, h)
        panels = [panel(164, 314), panel(328, 628)]
        smalls = [shot(f'<div style="width:{n}px;height:{n}px;background:#fff;display:grid;place-items:center"><img src="{svg_url("logo.svg")}" width="{n}" height="{n}"></div>', n, n)
                  for n in (55, 110)]
        b.close()

    renders[1024].save(OUT / 'icon-1024.png')
    renders[512].save(OUT / 'icon-512.png')
    renders[256].save(OUT / 'icon-256.png')
    ico_sizes = (16, 20, 24, 32, 40, 48, 64, 128, 256)
    renders[256].save(OUT / 'icon.ico', format='ICO', sizes=[(s, s) for s in ico_sizes],
                      append_images=[renders[s] for s in ico_sizes if s != 256])
    renders[1024].save(OUT / 'icon.icns', format='ICNS')
    for i, im in enumerate(panels):
        im.convert('RGB').save(OUT / f'wizard-large-{i + 1}.bmp')
    for i, im in enumerate(smalls):
        im.convert('RGB').save(OUT / f'wizard-small-{i + 1}.bmp')
    tray.save(BRAND / 'tray.png')
    renders[32].save(BRAND / 'favicon-32.png')
    renders[256].resize((180, 180), Image.LANCZOS).save(BRAND / 'apple-touch-icon.png')
    renders[512].resize((192, 192), Image.LANCZOS).save(BRAND / 'icon-192.png')
    renders[512].save(BRAND / 'icon-512.png')
    print('icons written to', OUT, 'and', BRAND)


if __name__ == '__main__':
    main()
