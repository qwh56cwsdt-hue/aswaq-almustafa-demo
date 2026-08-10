"""Download offline static assets (Bootstrap, jQuery, Font Awesome + webfonts)."""

import urllib.request
from pathlib import Path

STATIC = Path(__file__).parent / "app" / "static" / "vendor"
FONTS = Path(__file__).parent / "app" / "static" / "fonts"

ASSETS = {
    "bootstrap/bootstrap.min.css": "https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css",
    "bootstrap/bootstrap.bundle.min.js": "https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js",
    "jquery/jquery.min.js": "https://cdn.jsdelivr.net/npm/jquery@3.7.1/dist/jquery.min.js",
    "fontawesome/css/all.min.css": "https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css",
    "chartjs/chart.umd.min.js": "https://cdn.jsdelivr.net/npm/chart.js@4.4.4/dist/chart.umd.min.js",
}

# Arabic-supporting TTF used to render PDF reports (reportlab ships no Arabic
# glyphs at all) - Amiri is OFL-licensed and mirrored as static Regular/Bold
# TTF files inside the google/fonts repo, so it can be fetched reliably via
# the jsDelivr GitHub mirror (plain raw.githubusercontent.com is flaky here).
PDF_FONTS = {
    "Amiri-Regular.ttf": "https://cdn.jsdelivr.net/gh/google/fonts@main/ofl/amiri/Amiri-Regular.ttf",
    "Amiri-Bold.ttf": "https://cdn.jsdelivr.net/gh/google/fonts@main/ofl/amiri/Amiri-Bold.ttf",
}

WEBFONTS = [
    "fa-solid-900.woff2",
    "fa-solid-900.ttf",
    "fa-regular-400.woff2",
    "fa-regular-400.ttf",
    "fa-brands-400.woff2",
    "fa-brands-400.ttf",
]
WEBFONTS_BASE = "https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/webfonts/"


def download_assets():
    for rel_path, url in ASSETS.items():
        dest = STATIC / rel_path
        dest.parent.mkdir(parents=True, exist_ok=True)
        print(f"Downloading {rel_path}...")
        urllib.request.urlretrieve(url, dest)

    webfonts_dir = STATIC / "fontawesome" / "webfonts"
    webfonts_dir.mkdir(parents=True, exist_ok=True)
    for font_file in WEBFONTS:
        dest = webfonts_dir / font_file
        print(f"Downloading webfonts/{font_file}...")
        try:
            urllib.request.urlretrieve(WEBFONTS_BASE + font_file, dest)
        except Exception as e:
            print(f"  تعذّر تنزيل {font_file}: {e}")

    FONTS.mkdir(parents=True, exist_ok=True)
    for font_file, url in PDF_FONTS.items():
        dest = FONTS / font_file
        print(f"Downloading fonts/{font_file}...")
        try:
            urllib.request.urlretrieve(url, dest)
        except Exception as e:
            print(f"  تعذّر تنزيل {font_file}: {e}")

    print("تم تنزيل جميع الملفات — الأيقونات وتقارير الـ PDF ستعمل بدون إنترنت الآن.")


if __name__ == "__main__":
    download_assets()
