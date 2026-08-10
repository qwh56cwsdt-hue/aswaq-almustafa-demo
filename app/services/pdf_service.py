"""
Arabic-native PDF report generation - fully offline (no external fonts/services).

reportlab ships with zero Arabic glyphs and does not shape or bidi-reorder
Arabic text on its own: drawn as-is, Arabic letters would show disconnected
(each in isolated form) and left-to-right (backwards). ``ar()`` below fixes
both problems for every piece of text before it reaches the page:
  1. arabic_reshaper joins letters into their correct initial/medial/final
     presentation forms.
  2. python-bidi runs the Unicode Bidi Algorithm so the visual order matches
     how a human actually reads it right-to-left (numbers/Latin text mixed in
     stay left-to-right automatically).

A bundled Amiri TTF (OFL-licensed, static Regular/Bold) supplies the actual
Arabic glyphs so nothing is fetched at runtime - reports work with zero
internet, exactly like the rest of the app.
"""

import io
from datetime import datetime
from pathlib import Path

import arabic_reshaper
from bidi.algorithm import get_display
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm, mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

from app.config import RESOURCE_DIR

PRIMARY = colors.HexColor("#1a7f4e")
PRIMARY_DARK = colors.HexColor("#145c39")
LIGHT_BG = colors.HexColor("#eef6f1")
STRIPE_BG = colors.HexColor("#f7f9fb")
GREY = colors.HexColor("#666666")
RED = colors.HexColor("#c0392b")
BORDER = colors.HexColor("#dee2e6")

_FONTS_READY = False


def _register_fonts():
    global _FONTS_READY
    if _FONTS_READY:
        return
    candidates = [
        RESOURCE_DIR / "app" / "static" / "fonts",
        RESOURCE_DIR / "static" / "fonts",
        Path(__file__).resolve().parent.parent / "static" / "fonts",
    ]
    last_err = None
    for fonts_dir in candidates:
        regular = fonts_dir / "Amiri-Regular.ttf"
        bold = fonts_dir / "Amiri-Bold.ttf"
        if not regular.exists() or not bold.exists():
            last_err = FileNotFoundError(f"fonts missing in {fonts_dir}")
            continue
        try:
            pdfmetrics.registerFont(TTFont("Arabic", str(regular)))
            pdfmetrics.registerFont(TTFont("Arabic-Bold", str(bold)))
            _FONTS_READY = True
            return
        except Exception as e:
            last_err = e
    raise RuntimeError(
        f"تعذّر تحميل خطوط PDF العربية (Amiri). المسارات: "
        f"{[str(c) for c in candidates]}. التفاصيل: {last_err}"
    )


def ar(text):
    """Reshape + bidi-reorder any text so Arabic renders correctly in the PDF."""
    if text is None:
        return ""
    text = str(text)
    if not text:
        return text
    try:
        return get_display(arabic_reshaper.reshape(text))
    except Exception:
        return text


def money_ar(amount, currency="د.ع"):
    try:
        amount = float(amount or 0)
    except (TypeError, ValueError):
        amount = 0
    return ar(f"{amount:,.0f} {currency}")


_style_cache = {}


def _style(name, **kwargs):
    key = (name, tuple(sorted(kwargs.items())))
    if key not in _style_cache:
        _style_cache[key] = ParagraphStyle(name, **kwargs)
    return _style_cache[key]


def _cell(text, *, bold=False, size=9, color=colors.black, align=TA_RIGHT):
    style = _style(
        f"cell-{bold}-{size}-{color}-{align}",
        fontName="Arabic-Bold" if bold else "Arabic",
        fontSize=size,
        leading=size + 4,
        textColor=color,
        alignment=align,
    )
    return Paragraph(ar(text) if not isinstance(text, Paragraph) else text, style)


def _header_footer(store_name, title, generated_at):
    def draw(canvas, doc):
        canvas.saveState()
        width, height = doc.pagesize
        # Top brand bar
        canvas.setFillColor(PRIMARY)
        canvas.rect(0, height - 2.2 * cm, width, 2.2 * cm, fill=1, stroke=0)
        canvas.setFillColor(colors.white)
        canvas.setFont("Arabic-Bold", 16)
        canvas.drawRightString(width - 1.5 * cm, height - 1.1 * cm, ar(store_name))
        canvas.setFont("Arabic", 11)
        canvas.drawRightString(width - 1.5 * cm, height - 1.75 * cm, ar(title))

        # Footer
        canvas.setStrokeColor(BORDER)
        canvas.line(1.5 * cm, 1.4 * cm, width - 1.5 * cm, 1.4 * cm)
        canvas.setFillColor(GREY)
        canvas.setFont("Arabic", 8)
        canvas.drawRightString(width - 1.5 * cm, 0.9 * cm, ar(f"تم الإنشاء بواسطة نظام {store_name} — {generated_at}"))
        canvas.drawString(1.5 * cm, 0.9 * cm, f"Page {doc.page}")
        canvas.restoreState()

    return draw


def build_report_pdf(
    title,
    store_name="أسواق المصطفى",
    meta_lines=None,
    kpis=None,
    tables=None,
    landscape_mode=False,
):
    """
    Build a fully-formatted, Arabic-correct PDF report and return raw bytes.

    meta_lines: list[str] - small grey lines under the title (date range etc.)
    kpis: list[(label, value)] - a row of highlighted summary boxes
    tables: list[dict] - each: {
        "heading": str | None,
        "headers": [str, ...]      # in natural Arabic reading order (right-to-left)
        "rows": [[cell, ...], ...] # same column order as headers
        "col_weights": [float,...] optional relative widths (same order as headers)
        "bold_last_row": bool      # render the final row (e.g. totals) bold
    }
    """
    _register_fonts()
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M")
    buf = io.BytesIO()
    pagesize = landscape(A4) if landscape_mode else A4
    doc = SimpleDocTemplate(
        buf,
        pagesize=pagesize,
        rightMargin=1.5 * cm,
        leftMargin=1.5 * cm,
        topMargin=3.0 * cm,
        bottomMargin=1.8 * cm,
    )

    story = []

    if meta_lines:
        for line in meta_lines:
            story.append(Paragraph(ar(line), _style("meta", fontName="Arabic", fontSize=9.5, textColor=GREY, alignment=TA_RIGHT, spaceAfter=2)))
        story.append(Spacer(1, 6))

    if kpis:
        avail_width = pagesize[0] - doc.leftMargin - doc.rightMargin
        n = len(kpis)
        col_w = avail_width / n
        kpi_cells = []
        for label, value in kpis:
            inner = Table(
                [[Paragraph(ar(str(value)), _style("kpi-val", fontName="Arabic-Bold", fontSize=13, alignment=TA_CENTER, textColor=PRIMARY_DARK))],
                 [Paragraph(ar(label), _style("kpi-lbl", fontName="Arabic", fontSize=8.5, alignment=TA_CENTER, textColor=GREY))]],
                colWidths=[col_w - 6],
            )
            inner.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
                ("BOX", (0, 0), (-1, -1), 0.6, BORDER),
                ("TOPPADDING", (0, 0), (-1, 0), 8),
                ("BOTTOMPADDING", (0, -1), (-1, -1), 8),
                ("TOPPADDING", (0, 1), (-1, 1), 0),
            ]))
            kpi_cells.append(inner)
        kpi_row = Table([kpi_cells], colWidths=[col_w] * n)
        kpi_row.setStyle(TableStyle([
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        story.append(kpi_row)
        story.append(Spacer(1, 14))

    for tbl in (tables or []):
        headers = tbl.get("headers") or []
        rows = tbl.get("rows") or []
        heading = tbl.get("heading")
        bold_last = tbl.get("bold_last_row", False)

        block = []
        if heading:
            block.append(Paragraph(ar(heading), _style("tblhead", fontName="Arabic-Bold", fontSize=12.5, textColor=PRIMARY_DARK, alignment=TA_RIGHT, spaceAfter=6)))

        if not rows:
            block.append(Paragraph(ar("لا توجد بيانات لعرضها"), _style("empty", fontName="Arabic", fontSize=9.5, textColor=GREY, alignment=TA_CENTER)))
            block.append(Spacer(1, 14))
            story.extend(block)
            continue

        avail_width = pagesize[0] - doc.leftMargin - doc.rightMargin
        weights = tbl.get("col_weights") or [1] * len(headers)
        total_w = sum(weights)
        col_widths = [avail_width * w / total_w for w in weights]
        # Reverse column order: callers pass columns in natural Arabic
        # reading order (rightmost/most-important first); reportlab lays
        # out column 0 at the physical left edge, so flip here once instead
        # of forcing every call site to think in physical left-to-right terms.
        header_cells = [_cell(h, bold=True, size=9.5, color=colors.white) for h in reversed(headers)]
        data = [header_cells]
        for r_i, row in enumerate(rows):
            is_last_bold = bold_last and r_i == len(rows) - 1
            data.append([_cell(c, bold=is_last_bold, size=9) for c in reversed(row)])

        table = Table(data, colWidths=list(reversed(col_widths)), repeatRows=1)
        style = [
            ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
            ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ]
        for i in range(1, len(data)):
            if i % 2 == 0:
                style.append(("BACKGROUND", (0, i), (-1, i), STRIPE_BG))
        if bold_last:
            style.append(("BACKGROUND", (0, -1), (-1, -1), LIGHT_BG))
            style.append(("LINEABOVE", (0, -1), (-1, -1), 1, PRIMARY))
        table.setStyle(TableStyle(style))
        block.append(table)
        block.append(Spacer(1, 16))
        story.extend(block)

    if not tables and not kpis:
        story.append(Paragraph(ar("لا توجد بيانات لعرضها"), _style("empty2", fontName="Arabic", fontSize=10, textColor=GREY, alignment=TA_CENTER)))

    draw_fn = _header_footer(store_name, title, generated_at)
    doc.build(story, onFirstPage=draw_fn, onLaterPages=draw_fn)
    return buf.getvalue()


def pdf_response(pdf_bytes, filename):
    """
    Save PDF to disk and open it with the system viewer.

    Critical for the desktop window (pywebview): navigating the window to a
    raw PDF / attachment download often CRASHES or closes the whole app.
    Arabic characters in HTTP headers also crash Waitress (latin-1). So we
    never stream the PDF into the window and never put non-ASCII in headers —
    we write an ASCII-named file, open it externally, and return a tiny HTML
    confirmation page instead.
    """
    import os
    import threading

    from flask import render_template_string

    from app.config import BASE_DIR

    export_dir = BASE_DIR / "exports"
    export_dir.mkdir(parents=True, exist_ok=True)
    # ASCII-only filename — safe for Windows + HTTP + Waitress.
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = export_dir / f"report_{stamp}.pdf"
    out_path.write_bytes(pdf_bytes)

    def _open():
        try:
            if os.name == "nt":
                os.startfile(str(out_path))  # noqa: S606
        except Exception as e:
            print(f"  [PDF] تعذّر فتح الملف: {e}")

    threading.Thread(target=_open, daemon=True).start()

    title = filename or "report.pdf"
    return render_template_string(
        """
        <!doctype html>
        <html lang="ar" dir="rtl">
        <head><meta charset="utf-8"><title>تم إنشاء PDF</title>
        <style>
          body{font-family:Tahoma,Arial,sans-serif;background:#f4f7f5;margin:0;padding:40px;text-align:center}
          .box{max-width:520px;margin:40px auto;background:#fff;border-radius:12px;padding:28px;
               box-shadow:0 2px 12px rgba(0,0,0,.08)}
          h2{color:#1a7f4e;margin-top:0}
          p{color:#444;line-height:1.7}
          code{display:block;background:#eef6f1;padding:10px;border-radius:8px;margin:12px 0;word-break:break-all;font-size:13px}
          a{display:inline-block;margin:8px 6px;padding:10px 18px;background:#1a7f4e;color:#fff;
            text-decoration:none;border-radius:8px}
          a.sec{background:#6c757d}
        </style>
        </head>
        <body>
          <div class="box">
            <h2>تم إنشاء ملف PDF</h2>
            <p>تم حفظ التقرير وفتحه في برنامج القراءة.</p>
            <p><strong>{{ title }}</strong></p>
            <code>{{ path }}</code>
            <p>
              <a href="javascript:history.back()">رجوع</a>
              <a class="sec" href="/">الرئيسية</a>
            </p>
          </div>
        </body>
        </html>
        """,
        title=title,
        path=str(out_path),
    )
