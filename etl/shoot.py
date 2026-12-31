#!/usr/bin/env python3
"""Capture full-page screenshots of the running site for visual review.

Usage: python etl/shoot.py /tmp/shots [--width 1440] [--base http://127.0.0.1:34819]
Defaults to the Vite dev server; pass --base to shoot the nginx build instead.
"""
import sys
import pathlib

from playwright.sync_api import sync_playwright

PAGES = [
    ('home', '/'),
    ('data', '/data'),
    ('about', '/about'),
    ('studies', '/studies'),
    ('contrasts', '/contrasts'),
    ('enzymes', '/enzymes'),
    ('core', '/core'),
    ('axes', '/axes'),
    ('download', '/download'),
    ('limitations', '/limitations'),
    ('enzyme-5138', '/enzymes/5.1.3.8'),
    ('contrast-2', '/contrasts/2'),
    ('axis-drugs', '/axes/drugs-clinical'),
]


def main():
    out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else '/tmp/shots')
    width = int(sys.argv[sys.argv.index('--width') + 1]) if '--width' in sys.argv else 1440
    base = (sys.argv[sys.argv.index('--base') + 1] if '--base' in sys.argv
            else 'http://127.0.0.1:34819')
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=str(pathlib.Path.home() /
                                    '.cache/ms-playwright/chromium-1254/chrome-linux64/chrome'),
                                    args=['--no-sandbox'])
        page = browser.new_page(viewport={'width': width, 'height': 1000},
                                device_scale_factor=1)
        for name, path in PAGES:
            page.goto(base + path, wait_until='networkidle')
            page.wait_for_timeout(700)
            dest = out / f'{name}.png'
            page.screenshot(path=str(dest), full_page=True)
            print('%-16s %s' % (name, dest))
        browser.close()


if __name__ == '__main__':
    main()
