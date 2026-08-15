#!/usr/bin/env python3
"""Build the Method of Frobenius Word report with verified sources."""
from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parent
FIG = ROOT / "figures"
ASSETS = ROOT / "assets"
OUT = ROOT / "Method_of_Frobenius_Report.docx"

HEADING = RGBColor(0x00, 0x33, 0x66)  # dark blue
BODY = RGBColor(0x5C, 0x33, 0x17)  # dark brown
EQ = RGBColor(0x00, 0x46, 0x4B)  # dark teal
GOLD = RGBColor(0x8A, 0x6A, 0x1B)
FONT = "Times New Roman"

def set_run_font(run, size=14, bold=False, italic=False, color=BODY, name=FONT):
    run.font.name = name
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    run.font.color.rgb = color
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attr), name)


def shade_paragraph(paragraph, fill="E8EEF4"):
    ppr = paragraph._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    ppr.append(shd)


def set_spacing(p, before=0, after=8, line=270):
    pf = p.paragraph_format
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing = line / 240.0


def add_runs(p, text, size=14, bold=False, italic=False, color=BODY):
    r = p.add_run(text)
    set_run_font(r, size=size, bold=bold, italic=italic, color=color)
    return r


_SUB_MAP = str.maketrans("0123456789+-=()", "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎")
_SUP_MAP = str.maketrans("0123456789+-=()", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾")


def _matching_brace(s, open_idx):
    """open_idx points at '{'. Return index of matching '}' or -1."""
    depth = 0
    for i in range(open_idx, len(s)):
        if s[i] == "{":
            depth += 1
        elif s[i] == "}":
            depth -= 1
            if depth == 0:
                return i
    return -1


def _flatten_scripts(s):
    """Turn nested a_{n} / x^{2} inside a larger script into Unicode where possible."""
    out = []
    i = 0
    while i < len(s):
        if i + 2 < len(s) and s[i + 1] in "^_" and s[i + 2] == "{":
            kind = s[i + 1]
            j = _matching_brace(s, i + 2)
            if j != -1:
                inner = _flatten_scripts(s[i + 3 : j])
                base = s[i]
                if kind == "_":
                    out.append(base + inner.translate(_SUB_MAP))
                else:
                    out.append(base + inner.translate(_SUP_MAP))
                i = j + 1
                continue
        out.append(s[i])
        i += 1
    return "".join(out)


def add_math_runs(p, expr, size=14, color=EQ, bold=False, italic_letters=True):
    """Render text with ^{ } and _{ } markup as Word super/subscripts."""
    expr = (
        expr.replace("...", "…")
        .replace("!=", "≠")
        .replace("<=", "≤")
        .replace(">=", "≥")
        .replace("+-", "±")
        .replace("->", "→")
        .replace("*", "·")
    )
    i = 0
    n = len(expr)
    while i < n:
        if i + 2 < n and expr[i + 1] in "^_" and expr[i + 2] == "{":
            kind = expr[i + 1]
            j = _matching_brace(expr, i + 2)
            if j != -1:
                base = expr[i]
                inner = _flatten_scripts(expr[i + 3 : j])
                add_runs(
                    p,
                    base,
                    size=size,
                    italic=italic_letters and base.isalpha() and base not in "Σ∞",
                    color=color,
                    bold=bold,
                )
                r = p.add_run(inner)
                set_run_font(
                    r,
                    size=max(9, size - 3),
                    italic=True,
                    color=color,
                    bold=bold,
                )
                if kind == "^":
                    r.font.superscript = True
                else:
                    r.font.subscript = True
                i = j + 1
                continue
        ch = expr[i]
        italic = italic_letters and ch.isalpha() and ch not in "Σ∞"
        add_runs(p, ch, size=size, italic=italic, color=color, bold=bold)
        i += 1


def rich(doc, text, *, size=14, bold=False, italic=False, align="left",
         space_after=3, color=BODY, indent=0.0):
    """Paragraph that always renders math markup (for lists / outlines)."""
    p = doc.add_paragraph()
    p.alignment = {
        "justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
        "center": WD_ALIGN_PARAGRAPH.CENTER,
        "left": WD_ALIGN_PARAGRAPH.LEFT,
        "right": WD_ALIGN_PARAGRAPH.RIGHT,
    }[align]
    set_spacing(p, before=1, after=space_after, line=270)
    if indent:
        p.paragraph_format.left_indent = Cm(indent)
    add_math_runs(p, text, size=size, color=color, bold=bold, italic_letters=True)
    return p


def para(doc, text, *, size=14, bold=False, italic=False, align="justify",
         first=True, space_after=8, color=BODY, math=None):
    """Body paragraph. Set math=True/False, or auto-detect _{ } / ^{ } markup."""
    p = doc.add_paragraph()
    p.alignment = {
        "justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
        "center": WD_ALIGN_PARAGRAPH.CENTER,
        "left": WD_ALIGN_PARAGRAPH.LEFT,
        "right": WD_ALIGN_PARAGRAPH.RIGHT,
    }[align]
    set_spacing(p, before=0, after=space_after, line=270)
    if first and align == "justify":
        p.paragraph_format.first_line_indent = Cm(1.0)
    use_math = ("_{" in text or "^{" in text) if math is None else math
    if use_math:
        add_math_runs(p, text, size=size, color=color, bold=bold, italic_letters=True)
    else:
        add_runs(p, text, size=size, bold=bold, italic=italic, color=color)
    return p


def heading(doc, text, level=1):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    set_spacing(p, before=14 if level == 1 else 10, after=6, line=240)
    p.paragraph_format.keep_with_next = True
    size = 16 if level <= 2 else 14
    add_runs(p, text, size=size, bold=True, color=HEADING)
    return p


def equation(doc, expr, tag=""):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_spacing(p, before=5, after=5, line=270)
    shade_paragraph(p, "EAF3F2")
    add_math_runs(p, expr, size=14, color=EQ, bold=True, italic_letters=True)
    if tag:
        add_runs(p, "    " + tag, size=12, italic=True, color=GOLD)
    return p


def caption(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_spacing(p, before=2, after=10, line=240)
    add_runs(p, text, size=12, italic=True, color=HEADING)
    return p


def add_picture(doc, path, width=5.9):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_spacing(p, before=5, after=2, line=240)
    run = p.add_run()
    run.add_picture(str(path), width=Inches(width))
    return p


def page_break(doc):
    doc.add_page_break()


def set_cell_shading(cell, fill):
    tc = cell._tc
    tcpr = tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcpr.append(shd)


def add_table(doc, headers, rows, col_w=None):
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = "Table Grid"
    table.autofit = True
    for i, h in enumerate(headers):
        cell = table.rows[0].cells[i]
        cell.text = ""
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        add_runs(p, h, size=12, bold=True, color=RGBColor(0xFF, 0xFF, 0xFF))
        set_cell_shading(cell, "003366")
    for r_i, row in enumerate(rows):
        for c_i, val in enumerate(row):
            cell = table.rows[r_i + 1].cells[c_i]
            cell.text = ""
            p = cell.paragraphs[0]
            add_runs(p, val, size=11, color=BODY)
            if r_i % 2 == 1:
                set_cell_shading(cell, "F4EFE8")
            else:
                set_cell_shading(cell, "FFFFFF")
    doc.add_paragraph()
    return table


def add_page_number(paragraph):
    run = paragraph.add_run()
    set_run_font(run, size=10, color=HEADING)
    fld1 = OxmlElement("w:fldChar")
    fld1.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    fld2 = OxmlElement("w:fldChar")
    fld2.set(qn("w:fldCharType"), "end")
    run._r.append(fld1)
    run._r.append(instr)
    run._r.append(fld2)


def setup_document():
    doc = Document()
    section = doc.sections[0]
    section.page_width = Inches(8.27)
    section.page_height = Inches(11.69)
    section.top_margin = Inches(0.9)
    section.bottom_margin = Inches(0.85)
    section.left_margin = Inches(1.0)
    section.right_margin = Inches(1.0)

    style = doc.styles["Normal"]
    style.font.name = FONT
    style.font.size = Pt(14)
    style.font.color.rgb = BODY
    style.element.rPr.rFonts.set(qn("w:ascii"), FONT)
    style.element.rPr.rFonts.set(qn("w:hAnsi"), FONT)

    header = section.header
    header.is_linked_to_previous = False
    hp = header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    add_runs(hp, "Solving Differential Equations Using the Method of Frobenius",
             size=9, italic=True, color=HEADING)

    footer = section.footer
    footer.is_linked_to_previous = False
    fp = footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_runs(fp, "College of AL-hadaruh University  ·  ", size=9, color=HEADING)
    add_page_number(fp)
    return doc


def cover(doc):
    seal = ASSETS / "hadara_college_seal.png"
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_spacing(p, before=6, after=4, line=240)
    run = p.add_run()
    run.add_picture(str(seal), width=Inches(2.15))

    for line, size, bold in [
        ("Republic of Iraq", 13, False),
        ("Ministry of Higher Education and Scientific Research", 13, False),
        ("College of AL-hadaruh University", 16, True),
        ("Computer Technology Engineering", 14, True),
    ]:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_spacing(p, before=0, after=2, line=240)
        add_runs(p, line, size=size, bold=bold, color=HEADING)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_spacing(p, before=18, after=4, line=240)
    add_runs(p, "A Report on", size=14, italic=True, color=BODY)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_spacing(p, before=4, after=4, line=240)
    add_runs(p, "Solving Differential Equations Using the", size=18, bold=True, color=HEADING)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_spacing(p, before=0, after=10, line=240)
    add_runs(p, "Method of Frobenius", size=22, bold=True, color=HEADING)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_spacing(p, before=8, after=14, line=240)
    add_runs(p, "Mathematics  ·  First-year undergraduate report", size=13, italic=True, color=BODY)

    for label, value in [
        ("Submitted by", "ABAS ARKAN KHALED"),
        ("Supervised by", "Dr. Omar Abdel Rahman"),
        ("Academic year", "2025 – 2026"),
    ]:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_spacing(p, before=2, after=2, line=240)
        add_runs(p, label + ":  ", size=14, italic=True, color=BODY)
        add_runs(p, value, size=14, bold=True, color=HEADING)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_spacing(p, before=22, after=0, line=240)
    add_runs(p, "Official college seal from hadara.edu.iq  ·  EST. 2010",
             size=10, italic=True, color=GOLD)
    page_break(doc)


def front_matter(doc):
    heading(doc, "Declaration")
    para(
        doc,
        "I hereby declare that this report titled “Solving Differential Equations Using the "
        "Method of Frobenius” is my own work, prepared for the mathematics course during my "
        "first year of study. The material presented here has been written after studying "
        "classroom notes and the standard textbooks listed in the References. Wherever I used "
        "ideas or standard examples from those sources, I have cited them in the text. I "
        "understand that copying without citation is not allowed.",
    )
    para(
        doc,
        "Student name: ABAS ARKAN KHALED          Signature: ______________          Date: __________",
        first=False, align="left",
    )

    heading(doc, "Acknowledgement")
    para(
        doc,
        "First of all, I would like to thank my mathematics instructor, Dr. Omar Abdel Rahman, "
        "for explaining power series methods clearly in class. Without those lectures, this "
        "topic would have looked much more confusing. I also want to thank my classmates who "
        "discussed a few examples with me while I was preparing this report, especially when "
        "we got stuck on the indicial equation and the second independent solution. The "
        "college library copies of Boyce and DiPrima [2] and Zill [3] were the books I opened "
        "most often.",
    )

    heading(doc, "Abstract")
    para(
        doc,
        "This report studies the Method of Frobenius, a classical technique for solving linear "
        "ordinary differential equations that have a regular singular point. Many important "
        "equations in mathematics and physics, such as Bessel’s equation, cannot always be "
        "handled by the ordinary power series method. The idea, published by F. G. Frobenius "
        "in 1873 [1], is to look for solutions of the form",
    )
    equation(doc, "y = x^{r} Σ a_{n} x^{n} ,     a_{0} ≠ 0", "(0.1)")
    para(
        doc,
        "where r is a number determined from an indicial equation. In this report we review "
        "the background of power series solutions, explain ordinary and singular points, "
        "derive the recurrence relations that appear in Frobenius’s method, and discuss the "
        "three main cases that depend on the roots of the indicial equation. These cases are "
        "the standard organisation used in Boyce, DiPrima and Meade [2, Ch. 5] and in Zill "
        "[3, Ch. 6]. Several worked examples are included so that the steps can be followed "
        "carefully. We also mention briefly where this method is used and what its limitations "
        "are. The aim is not only to state the theorems, but also to show how a first-year "
        "student can apply the method step by step when solving exam-type problems.",
        first=False,
    )
    para(
        doc,
        "Keywords: Method of Frobenius; regular singular point; indicial equation; power "
        "series; ordinary differential equations; Bessel equation.",
        first=False, italic=True,
    )

    heading(doc, "Table of Contents")
    toc = [
        "Declaration",
        "Acknowledgement",
        "Abstract",
        "1. Introduction",
        "2. Preliminary Ideas",
        "    2.1 Ordinary Differential Equations of Second Order",
        "    2.2 Power Series and Radius of Convergence",
        "    2.3 Ordinary Points and Singular Points",
        "    2.4 The Ordinary Power Series Method (Quick Review)",
        "3. The Method of Frobenius",
        "    3.1 Motivation and Basic Idea",
        "    3.2 Statement of the Method",
        "    3.3 The Indicial Equation",
        "    3.4 Finding the Coefficients",
        "4. Classification of Cases",
        "    4.1 Case I: Distinct Roots Not Differing by an Integer",
        "    4.2 Case II: Equal Roots",
        "    4.3 Case III: Roots Differing by a Positive Integer",
        "5. Worked Examples",
        "    5.1 Example 1: Two Frobenius Series Solutions",
        "    5.2 Example 2: Equal Roots",
        "    5.3 Example 3: Roots Differing by an Integer",
        "    5.4 Example 4: Notes on Bessel’s Equation",
        "6. Comparison with Other Methods",
        "7. Applications and Importance",
        "8. Common Mistakes and Practical Advice",
        "9. Discussion",
        "10. Conclusion",
        "References  (verified sources)",
        "Appendix A: Useful Formulae",
        "Appendix B: Additional Practice Problems",
        "Appendix C: Sample Solution Outline for an Exam Question",
        "Appendix D: Additional Notes on Worked Calculations",
        "Appendix E: Source-check notes",
    ]
    for item in toc:
        p = doc.add_paragraph()
        set_spacing(p, before=0, after=1, line=240)
        add_runs(p, item, size=13, color=BODY)
    page_break(doc)


def body(doc):
    heading(doc, "1. Introduction")
    para(
        doc,
        "Linear differential equations appear in almost every first-year mathematics course "
        "that follows calculus. For equations with constant coefficients we already have a "
        "comfortable routine: write down the characteristic equation, look at the roots, and "
        "build the general solution from exponentials, sines and cosines, or polynomials "
        "times exponentials. Variable coefficients are less friendly. Even a simple-looking "
        "equation such as x y'' + y' + x y = 0 does not have a solution that can be written "
        "with a short list of elementary functions.",
    )
    para(
        doc,
        "Power series give a way forward. Near an ordinary point one may assume a Taylor "
        "series and compute coefficients from a recurrence. That method is explained in every "
        "standard textbook, for example Coddington [4, Ch. 3] and Rainville, Bedient and "
        "Bedient [5]. The difficulty starts when the expansion point is singular. Then a "
        "plain power series may miss the true leading behaviour of the solution. Frobenius’s "
        "contribution [1] was to allow a real (or complex) leading exponent r and to determine "
        "r from an algebraic equation before the coefficients are computed. Modern classroom "
        "presentations of this idea follow the same pattern: classify the point, write the "
        "ansatz, solve the indicial equation, then discuss three cases [2, §§5.4–5.7], [3, §6.3], "
        "[10], [11, §7.3].",
    )
    para(
        doc,
        "I chose this topic because it sits between calculation and theory. The algebra is "
        "long, but it is organised. Once the indicial roots are known, one already knows a "
        "great deal about the form of the second solution. That is useful in an examination, "
        "and it is also the reason the method is still taught to engineering students who "
        "will later meet Bessel functions in vibrations, heat flow, and electromagnetic waves "
        "[7, Ch. 5], [8, Ch. 14], [9].",
    )
    para(
        doc,
        "The rest of the report is organised as follows. Section 2 recalls the background that "
        "a first-year student needs. Section 3 states the method and derives the indicial "
        "equation. Section 4 classifies the three cases. Section 5 works four examples in "
        "detail. Sections 6–8 compare the method with other techniques, mention applications, "
        "and list common mistakes. Section 9 is a short discussion of what I learned while "
        "writing the report, and Section 10 concludes. The references were checked one by one; "
        "the details of that check are collected in Appendix E. Additional algebraic notes "
        "that support the worked examples are collected in Appendix D, so that the main "
        "chapters stay readable while the full calculations remain available for revision.",
    )

    heading(doc, "2. Preliminary Ideas")
    heading(doc, "2.1 Ordinary Differential Equations of Second Order")
    para(
        doc,
        "Most of the theory of Frobenius’s method is developed for second-order linear "
        "equations. A general second-order linear homogeneous ODE can be written as",
    )
    equation(doc, "a(x) y'' + b(x) y' + c(x) y = 0", "(2.1)")
    para(
        doc,
        "If a(x) is not zero, we may divide by a(x) and obtain the standard form used by "
        "Boyce, DiPrima and Meade [2, §5.4] and by Zill [3, §6.2],",
        first=False,
    )
    equation(doc, "y'' + P(x) y' + Q(x) y = 0", "(2.2)")
    para(
        doc,
        "where P(x) = b(x)/a(x) and Q(x) = c(x)/a(x). The behaviour of P and Q near a point "
        "x_{0} decides whether x_{0} is an ordinary point or a singular point. This "
        "classification is the starting point of series methods.",
        first=False,
    )
    para(
        doc,
        "We usually look for two linearly independent solutions y_{1} and y_{2}. Then the "
        "general solution is y = A y_{1} + B y_{2}, where A and B are arbitrary constants. "
        "In the Method of Frobenius these two solutions may both be series of Frobenius type, "
        "or one of them may involve a logarithm. Linearity is essential here. Because the "
        "equation is linear and homogeneous, any linear combination of solutions is again a "
        "solution. That is why finding two independent solutions is enough to write the "
        "general solution on an interval where those solutions remain valid [4].",
    )

    heading(doc, "2.2 Power Series and Radius of Convergence")
    para(
        doc,
        "A power series centred at x_{0} is an expression of the form",
    )
    equation(doc, "Σ a_{n} (x − x_{0})^{n} = a_{0} + a_{1}(x − x_{0}) + a_{2}(x − x_{0})^{2} + …", "(2.3)")
    para(
        doc,
        "For convenience, many examples are written with x_{0} = 0, so the series becomes "
        "Σ a_{n} x^{n}. Inside its interval of convergence, a power series may be "
        "differentiated and integrated term by term [5], [7]. That fact is used again and "
        "again when we substitute a series into a differential equation.",
        first=False,
    )
    para(
        doc,
        "The radius of convergence R tells us how far from the centre the series is "
        "guaranteed to converge. For series solutions of differential equations, R is often "
        "related to the distance from the expansion point to the nearest singular point of "
        "the coefficients [2, Thm. 5.3.1], [4]. In exam problems we are sometimes asked only "
        "for the recurrence and the first few terms, not for a full discussion of convergence. "
        "Still, it is good to remember that the series solution is local: it represents the "
        "solution near the chosen point.",
    )
    add_picture(doc, FIG / "fig08_radius.png", 5.6)
    caption(doc, "Figure 1. The radius of a series solution is limited by the nearest singularity of the coefficients.")
    para(
        doc,
        "Two operations are especially useful. If y = Σ a_{n} x^{n}, then",
        first=False,
    )
    equation(doc, "y' = Σ n a_{n} x^{n−1} ,     y'' = Σ n(n−1) a_{n} x^{n−2}", "(2.4)")
    para(
        doc,
        "When we use a Frobenius series, the powers are shifted by r, so the derivatives look "
        "slightly different, but the idea is the same. One also needs to shift the summation "
        "index from time to time, for example by writing m = n − 1 or m = n − 2, so that "
        "every series displays the same power of x. This bookkeeping step is where many "
        "calculation errors occur.",
        first=False,
    )

    heading(doc, "2.3 Ordinary Points and Singular Points")
    para(
        doc,
        "Let the equation be written as (2.2). A point x_{0} is called an ordinary point if "
        "P and Q are analytic at x_{0}. Otherwise x_{0} is a singular point. The singular "
        "point is regular if (x − x_{0}) P(x) and (x − x_{0})^{2} Q(x) are analytic at x_{0}; "
        "otherwise it is irregular [2, §5.4], [3, §6.3], [12, Ch. 15]. This definition looks "
        "abstract the first time one sees it, but it is easy to apply in homework problems "
        "because P and Q are usually rational functions.",
    )
    add_picture(doc, FIG / "fig01_point_classification.png", 6.2)
    caption(doc, "Figure 2. How a first-year student can classify the expansion point before choosing a method.")
    para(
        doc,
        "A standard illustration is Bessel’s equation of order ν,",
        first=False,
    )
    equation(doc, "x^{2} y'' + x y' + (x^{2} − ν^{2}) y = 0", "(2.5)")
    para(
        doc,
        "In standard form, y'' + (1/x) y' + (1 − ν^{2}/x^{2}) y = 0. Then x P(x) = 1 and "
        "x^{2} Q(x) = x^{2} − ν^{2}, both analytic at 0, so x = 0 is a regular singular "
        "point [2, §5.7], [9, Ch. III]. Legendre’s equation",
        first=False,
    )
    equation(doc, "(1 − x^{2}) y'' − 2x y' + ℓ(ℓ + 1) y = 0", "(2.6)")
    para(
        doc,
        "has regular singular points at x = ±1. Those two examples already show why the "
        "classification matters: the interesting special functions of mathematical physics "
        "are born at regular singular points [8].",
        first=False,
    )

    heading(doc, "2.4 The Ordinary Power Series Method (Quick Review)")
    para(
        doc,
        "If x_{0} is an ordinary point, one may assume y = Σ a_{n} (x − x_{0})^{n} with two "
        "free coefficients a_{0} and a_{1}. Substituting into (2.2) produces a recurrence "
        "that determines a_{n} for n ≥ 2. The two free coefficients correspond to the two "
        "arbitrary constants in the general solution [5], [10]. This method fails, or at "
        "least becomes incomplete, at a regular singular point, because the true solution "
        "may behave like x^{r} with r not a non-negative integer. That is the motivation for "
        "the next section.",
    )

    heading(doc, "3. The Method of Frobenius")
    heading(doc, "3.1 Motivation and Basic Idea")
    para(
        doc,
        "Near a regular singular point the coefficients P and Q may blow up, but they do so "
        "in a controlled way. If we multiply (2.2) by x^{2} (taking x_{0} = 0 for simplicity), "
        "we obtain an equation of the form",
    )
    equation(doc, "x^{2} y'' + x p(x) y' + q(x) y = 0", "(3.1)")
    para(
        doc,
        "where p and q are analytic at 0 [2], [11]. The constant terms p(0) and q(0) already "
        "decide the leading powers. The simplest model is the Euler (Cauchy–Euler) equation",
        first=False,
    )
    equation(doc, "x^{2} y'' + A x y' + B y = 0", "(3.2)")
    para(
        doc,
        "for which one tries y = x^{r} and obtains the quadratic r(r − 1) + A r + B = 0. "
        "Frobenius’s idea is to keep that leading factor x^{r} and to multiply it by an "
        "analytic series that absorbs the higher terms of p(x) and q(x) [1], [6].",
        first=False,
    )
    add_picture(doc, FIG / "fig05_euler_model.png", 6.1)
    caption(doc, "Figure 3. The Euler equation is the skeleton of the Frobenius method.")
    add_picture(doc, FIG / "fig02_frobenius_ansatz.png", 6.1)
    caption(doc, "Figure 4. The Frobenius ansatz: a leading power times an ordinary power series.")

    heading(doc, "3.2 Statement of the Method")
    para(
        doc,
        "The working statement used in first-year courses is the following (see [2, Thm. 5.6.1], "
        "[3, §6.3], [10], [11, Thm. 7.3.1]). If x = 0 is a regular singular point of (2.2), "
        "then there exists at least one solution of the form",
    )
    equation(doc, "y = Σ a_{n} x^{n+r} ,     a_{0} ≠ 0", "(3.3)")
    para(
        doc,
        "valid in some punctured interval 0 < |x| < R. The number r is a root of the indicial "
        "equation derived below. A second independent solution always exists; it may be "
        "another series of the same type, or it may contain a factor ln x.",
        first=False,
    )
    para(
        doc,
        "The practical steps are these.",
    )
    steps = [
        "Step 1. Confirm that the point is a regular singular point.",
        "Step 2. Write the ansatz (3.3) with a0 ≠ 0.",
        "Step 3. Compute y' and y'', substitute into the ODE, and express everything as series in powers of x.",
        "Step 4. Collect the coefficient of the lowest power of x. This gives the indicial equation for r.",
        "Step 5. For each admissible root, obtain a recurrence for an and compute as many terms as required.",
        "Step 6. Identify the case (I, II or III) and, if needed, construct the logarithmic second solution.",
    ]
    for s in steps:
        p = doc.add_paragraph()
        set_spacing(p, before=1, after=2, line=240)
        p.paragraph_format.left_indent = Cm(0.6)
        add_runs(p, s, size=14, color=BODY)

    heading(doc, "3.3 The Indicial Equation")
    para(
        doc,
        "Write p(x) = p_{0} + p_{1} x + p_{2} x^{2} + … and q(x) = q_{0} + q_{1} x + … . "
        "Substitute (3.3) into (3.1). The derivatives are",
    )
    equation(doc, "y' = Σ (n+r) a_{n} x^{n+r−1}", "(3.4)")
    equation(doc, "y'' = Σ (n+r)(n+r−1) a_{n} x^{n+r−2}", "(3.5)")
    para(
        doc,
        "Looking at the lowest power x^{r} produces the indicial equation",
        first=False,
    )
    equation(doc, "r(r − 1) + p_{0} r + q_{0} = 0", "(3.6)")
    para(
        doc,
        "This quadratic is the heart of the method. It tells us the possible leading "
        "behaviours x^{r} near the singular point. If the original equation is already an "
        "Euler equation, then p(x) and q(x) are constant and (3.6) is exactly the Euler "
        "characteristic equation [2, §5.5], [5]. In that sense the indicial roots are the "
        "Euler exponents of the leading approximation.",
        first=False,
    )
    para(
        doc,
        "It is convenient to write F(r) = r(r − 1) + p_{0} r + q_{0}. Then F(r_{1}) = F(r_{2}) = 0. "
        "The same polynomial appears later in the recurrence: the coefficient of a_{n} is "
        "essentially F(n + r). That observation, already used by Frobenius [1], explains why "
        "a second series can fail when n + r_{2} equals the larger root r_{1}.",
    )

    heading(doc, "3.4 Finding the Coefficients")
    para(
        doc,
        "After the indicial equation has been solved, the remaining powers of x give a "
        "recurrence that determines a_{n} in terms of earlier coefficients. In many textbook "
        "problems the recurrence involves only a_{n} and a_{n−1}, or a_{n} and a_{n−2}. "
        "Two-term recurrences can often be written in closed form by iterating the relation "
        "[10]. Longer recurrences are still usable: one simply computes the first four or "
        "five coefficients by hand, which is what most examination questions ask for [3].",
    )
    para(
        doc,
        "A useful check is to substitute the first two or three terms back into the "
        "differential equation and confirm that the lowest powers cancel. If they do not, "
        "an index shift has usually been missed.",
    )

    heading(doc, "4. Classification of Cases")
    para(
        doc,
        "Let r_{1} and r_{2} be the roots of the indicial equation, with r_{1} ≥ r_{2}. The "
        "nature of the second solution is decided by the difference r_{1} − r_{2}. The "
        "standard three-case list appears in Boyce, DiPrima and Meade [2, §§5.6–5.7], Zill "
        "[3, §6.3], Trench [10], and Lebl [11, §7.3]. I have drawn it in Figure 5 because "
        "it is the first thing I now write in the margin of an exam paper.",
    )
    add_picture(doc, FIG / "fig03_three_cases.png", 6.2)
    caption(doc, "Figure 5. The three cases determined by the indicial roots r1 ≥ r2.")

    heading(doc, "4.1 Case I: Distinct Roots Not Differing by an Integer")
    para(
        doc,
        "If r_{1} − r_{2} is not an integer, both roots produce independent Frobenius series. "
        "The general solution near the singular point is",
    )
    equation(doc, "y = A x^{r_{1}} Σ a_{n} x^{n} + B x^{r_{2}} Σ b_{n} x^{n}", "(4.1)")
    para(
        doc,
        "Example situations include roots such as 1/3 and −1/2, or 2 and 1/2. The difference "
        "is not an integer, so neither recurrence hits a zero denominator. This is the "
        "cleanest case and the one that should be finished first in an examination [2], [10].",
        first=False,
    )

    heading(doc, "4.2 Case II: Equal Roots")
    para(
        doc,
        "If r_{1} = r_{2} = r, there is only one Frobenius series y_{1}. A second independent "
        "solution has the form",
    )
    equation(doc, "y_{2} = y_{1} ln x + x^{r} Σ c_{n} x^{n}", "(4.2)")
    para(
        doc,
        "This is the exact analogue of the Euler case y = (A + B ln x) x^{r}. The logarithm "
        "is not an optional decoration; it is forced by the repeated root [2], [6], [12]. "
        "Reduction of order, y_{2} = y_{1} ∫ exp(−∫ P dx) / y_{1}² dx, produces the same "
        "structure and is often the fastest way to see the logarithm appear.",
        first=False,
    )

    heading(doc, "4.3 Case III: Roots Differing by a Positive Integer")

    para(
        doc,
        "If r_{1} − r_{2} = N, where N is a positive integer, the larger root r_{1} always "
        "gives a Frobenius series. For the smaller root the recurrence may ask one to divide "
        "by F(N + r_{2}) = F(r_{1}) = 0. Two things can then happen [2], [11]:",
    )
    para(
        doc,
        "(a) The numerator of that step also vanishes, so a free coefficient appears and a "
        "second pure series still exists.",
        first=False,
    )
    para(
        doc,
        "(b) The numerator does not vanish, so the smaller root is blocked. The second "
        "solution then has the form",
        first=False,
    )
    equation(doc, "y_{2} = C y_{1} ln x + x^{r_{2}} Σ c_{n} x^{n}", "(4.3)")
    para(
        doc,
        "This case is the one that confuses students the most. It is also the case that "
        "appears in several classical equations, including Bessel’s equation of integer order "
        "[9]. A short memory aid is the following:",
        first=False,
    )
    for line in [
        "• If r1 − r2 is not an integer, expect two pure Frobenius series.",
        "• If r1 = r2, expect a logarithm in y2.",
        "• If r1 − r2 is a positive integer, be prepared for a logarithm, but check whether a second pure series still exists.",
    ]:
        p = doc.add_paragraph()
        set_spacing(p, before=1, after=2, line=240)
        p.paragraph_format.left_indent = Cm(0.5)
        add_runs(p, line, size=14, color=BODY)

    heading(doc, "5. Worked Examples")
    para(
        doc,
        "In this section we solve several equations in detail. I have tried to write the "
        "algebra in the same style that one would use in an answer booklet: not too short, "
        "and not filled with unnecessary commentary. The first example is a standard Case I "
        "equation of the type used in [3] and [5].",
    )

    heading(doc, "5.1 Example 1: Two Frobenius Series Solutions")
    para(
        doc,
        "Solve the equation",
    )
    equation(doc, "2x y'' + y' − y = 0", "(5.1)")
    para(
        doc,
        "about the regular singular point x = 0.",
        first=False,
    )
    para(
        doc,
        "First we check the type of the point. Divide by 2x (for x ≠ 0) to get "
        "y'' + (1/(2x)) y' − (1/(2x)) y = 0. Then x P(x) = 1/2 and x^{2} Q(x) = −x/2, both "
        "analytic at 0. So x = 0 is a regular singular point.",
    )
    para(
        doc,
        "Assume y = Σ a_{n} x^{n+r} with a_{0} ≠ 0. Then y' and y'' are given by (3.4) and "
        "(3.5). Substitute into (5.1):",
    )
    equation(doc, "2x Σ (n+r)(n+r−1) a_{n} x^{n+r−2} + Σ (n+r) a_{n} x^{n+r−1} − Σ a_{n} x^{n+r} = 0", "(5.2)")
    para(
        doc,
        "Simplify the first sum and combine with the second:",
        first=False,
    )
    equation(doc, "Σ (n+r)(2n + 2r − 1) a_{n} x^{n+r−1} − Σ a_{n} x^{n+r} = 0", "(5.3)")
    para(
        doc,
        "Separating the lowest power coming from n = 0 in the first series gives the indicial "
        "equation r(2r − 1) a_{0} = 0. Since a_{0} ≠ 0,",
        first=False,
    )
    equation(doc, "r(2r − 1) = 0    ⇒    r = 0    or    r = 1/2", "(5.4)")
    para(
        doc,
        "The difference of the roots is 1/2, which is not an integer. Therefore we expect two "
        "independent Frobenius series (Case I). For n ≥ 1 the recurrence is",
        first=False,
    )
    equation(doc, "a_{n} = a_{n−1} / [ (n+r)(2n + 2r − 1) ]", "(5.5)")
    para(
        doc,
        "Solution for r = 1/2. Here a_{n} = a_{n−1} / [2n (n + 1/2)]. Starting from a_{0} we "
        "obtain a_{1} = a_{0}/3, a_{2} = a_{0}/30, a_{3} = a_{0}/630. Therefore one solution is",
    )
    equation(doc, "y_{1} = a_{0} x^{1/2} ( 1 + (1/3)x + (1/30)x^{2} + (1/630)x^{3} + … )", "(5.6)")
    para(
        doc,
        "Solution for r = 0. Now a_{n} = a_{n−1} / [n(2n − 1)]. Then a_{1} = a_{0}, "
        "a_{2} = a_{0}/6, a_{3} = a_{0}/90. So",
        first=False,
    )
    equation(doc, "y_{2} = a_{0} ( 1 + x + (1/6)x^{2} + (1/90)x^{3} + … )", "(5.7)")
    para(
        doc,
        "Taking a_{0} = 1 in each series for simplicity, the general solution near x = 0 may "
        "be written as y = A y_{1} + B y_{2}. This example shows the cleanest situation: two "
        "different roots not differing by an integer, and two pure series solutions.",
        first=False,
    )
    add_picture(doc, FIG / "fig07_example1_coeffs.png", 5.8)
    caption(doc, "Figure 6. The coefficients of Example 1 decrease quickly, which is typical of a two-term recurrence.")

    heading(doc, "5.2 Example 2: Equal Roots")
    para(
        doc,
        "Consider the equation",
    )
    equation(doc, "x y'' + y' − 4x y = 0", "(5.8)")
    para(
        doc,
        "Again x = 0 is a regular singular point, since in standard form P = 1/x and Q = −4, "
        "so x P = 1 and x^{2} Q = −4x^{2} are analytic at 0.",
        first=False,
    )
    para(
        doc,
        "Using y = Σ a_{n} x^{n+r}, a short calculation gives the indicial equation r^{2} = 0, "
        "so r = 0 is a repeated root. One solution is an ordinary power series. Substituting "
        "r = 0 and working out the recurrence leads to",
    )
    equation(doc, "a_{n} = 4 a_{n−2} / n^{2}     (n ≥ 2)", "(5.9)")
    para(
        doc,
        "with a_{1} = 0 if we start carefully from the n = 1 relation. Thus only even powers "
        "survive when a_{1} = 0. Choosing a_{0} = 1 and a_{1} = 0, we obtain",
        first=False,
    )
    equation(doc, "y_{1} = 1 + x^{2} + (1/4)x^{4} + (1/36)x^{6} + …", "(5.10)")
    para(
        doc,
        "In fact this series is related to a modified Bessel function [7], [9], but we do not "
        "need that name to write the solution for a course assignment. Because the root is "
        "repeated, a second solution has the form y_{2} = y_{1} ln x + Σ c_{n} x^{n}. If we "
        "use reduction of order, y_{2} = v y_{1} with",
        first=False,
    )
    equation(doc, "v' = exp(−∫ dx/x) / y_{1}² = 1/(x y_{1}²)", "(5.11)")
    para(
        doc,
        "Since y_{1} = 1 + x^{2} + … , we have 1/y_{1}² = 1 − 2x^{2} + … near zero. "
        "Therefore v' = (1/x)(1 − 2x^{2} + …) = 1/x − 2x + … and v = ln x − x^{2} + … . "
        "Multiplying by y_{1} again shows that y_{2} really does contain y_{1} ln x plus an "
        "analytic series. For the purposes of this report, the important point is the "
        "structure of y_{2}, not every coefficient. This example illustrates Case II: "
        "whenever the indicial equation has a double root, expect a logarithm in the second "
        "solution [2], [6].",
        first=False,
    )

    heading(doc, "5.3 Example 3: Roots Differing by an Integer")
    para(
        doc,
        "Let us solve",
    )
    equation(doc, "x^{2} y'' + x y' + (x − 1/4) y = 0", "(5.12)")
    para(
        doc,
        "near x = 0. In standard form, P(x) = 1/x and Q(x) = (x − 1/4)/x^{2}. Then x P = 1 "
        "and x^{2} Q = x − 1/4, both analytic at 0, so the singularity is regular.",
        first=False,
    )
    para(
        doc,
        "Assume y = Σ a_{n} x^{n+r} with a_{0} ≠ 0. Substitute into the ODE and combine "
        "the unshifted terms:",
    )
    equation(doc, "Σ [ (n+r)^{2} − 1/4 ] a_{n} x^{n+r} + Σ a_{n} x^{n+r+1} = 0", "(5.13)")
    para(
        doc,
        "The lowest power comes from n = 0 in the first sum: (r^{2} − 1/4) a_{0} = 0, so "
        "r = 1/2 or r = −1/2. Here r_{1} − r_{2} = 1, which is a positive integer. So we "
        "are in Case III. The larger root r = 1/2 is safe. After shifting the second sum, "
        "the recurrence for n ≥ 1 is",
        first=False,
    )
    equation(doc, "a_{n} = − a_{n−1} / [ (n+r)^{2} − 1/4 ]", "(5.14)")
    para(
        doc,
        "For r = 1/2 this becomes a_{n} = − a_{n−1} / [n(n+1)]. Hence a_{1} = −a_{0}/2, "
        "a_{2} = a_{0}/12, a_{3} = −a_{0}/144, and",
    )
    equation(doc, "y_{1} = a_{0} x^{1/2} ( 1 − (1/2)x + (1/12)x^{2} − (1/144)x^{3} + … )", "(5.15)")
    para(
        doc,
        "For r = −1/2 the denominator becomes n(n − 1). At n = 1 this denominator is zero. "
        "Looking at the recurrence before division, [ (1 − 1/2)^{2} − 1/4 ] a_{1} + a_{0} = 0, "
        "that is 0 · a_{1} + a_{0} = 0. Since a_{0} ≠ 0, we obtain a contradiction. Therefore "
        "there is no Frobenius series solution belonging to r = −1/2. The second independent "
        "solution must involve a logarithm:",
        first=False,
    )
    equation(doc, "y_{2} = C y_{1} ln x + x^{−1/2} Σ c_{n} x^{n}", "(5.16)")
    para(
        doc,
        "One can determine C and the coefficients c_{n} by substitution or by reduction of "
        "order. The detailed algebra is longer than the first solution, but the form itself "
        "is the main lesson of Case III: the smaller root is not automatically successful "
        "[2], [11].",
        first=False,
    )

    heading(doc, "5.4 Example 4: Notes on Bessel’s Equation")
    para(
        doc,
        "Bessel’s equation of order ν is (2.5). As already checked, x = 0 is a regular "
        "singular point. The indicial equation turns out to be r^{2} − ν^{2} = 0, so r = ±ν "
        "[2, §5.7], [7], [9]. If 2ν is not an integer, both roots give independent Frobenius "
        "series. The solution associated with r = ν is (up to a constant factor) the Bessel "
        "function of the first kind J_{ν}(x),",
    )
    equation(doc, "J_{ν}(x) = Σ (−1)^{k} / (k! Γ(k+ν+1))  (x/2)^{2k+ν}", "(5.17)")
    para(
        doc,
        "When ν is an integer, the second solution is no longer given by J_{−ν}(x) in an "
        "independent way; instead one introduces the Bessel function of the second kind "
        "Y_{ν}(x), which contains a logarithmic term [9, Ch. III]. That is Case III (or "
        "Case II when ν = 0) written in the language of special functions.",
        first=False,
    )
    add_picture(doc, FIG / "fig04_bessel_j0_j1.png", 6.0)
    caption(doc, "Figure 7. J0(x) and J1(x), obtained from the Frobenius series (5.17). These are the functions that appear in circular-membrane problems [7], [8].")
    para(
        doc,
        "Bessel’s equation is one of the main reasons Frobenius’s method exists in the "
        "syllabus. Once the indicial roots ±ν are known, the classification into Cases I–III "
        "explains why integer order is more delicate. Applications of Bessel functions "
        "include vibrations of a circular drum, temperature in a cylinder, and modes of a "
        "circular waveguide [7], [8]. Watson’s treatise [9] remains the classical reference "
        "if one later needs identities rather than the first-year derivation.",
        first=False,
    )

    heading(doc, "6. Comparison with Other Methods")
    para(
        doc,
        "It helps to see Frobenius’s method as one tool among several, not as a replacement "
        "for everything else.",
    )
    add_table(
        doc,
        ["Method", "When it is natural", "What it gives"],
        [
            ["Constant-coefficient recipe", "P and Q constant", "Exponentials / sin / cos"],
            ["Ordinary power series", "Ordinary point", "Two Taylor series"],
            ["Method of Frobenius", "Regular singular point", "x^r series, sometimes ln x"],
            ["Reduction of order", "One solution already known", "A second solution"],
            ["Laplace transforms", "IVPs, piecewise forcing", "An algebraic equation in s"],
            ["Numerical methods", "No closed form needed", "Approximate values"],
        ],
    )
    caption(doc, "Table 1. Where the Method of Frobenius sits among the methods taught in a first differential-equations course [3], [7].")
    para(
        doc,
        "Reduction of order is not a rival; it is a partner. After the first Frobenius "
        "series has been found, reduction of order is often the cleanest way to see whether "
        "a logarithm appears [5]. Laplace transforms are powerful for initial-value problems "
        "with constant coefficients, but they do not replace a local series analysis near a "
        "singular point. Numerical methods can plot a solution, yet they do not explain the "
        "x^{r} behaviour as x → 0. That explanation is exactly what the indicial equation "
        "provides [4], [12].",
        first=False,
    )

    heading(doc, "7. Applications and Importance")
    para(
        doc,
        "The method is not only an examination technique. After separation of variables in "
        "polar or cylindrical coordinates, the radial equation is often an Euler equation or "
        "a Bessel equation [7], [8]. Boundedness conditions then select which indicial root "
        "is physically acceptable. A solution that behaves like x^{−ν} near the origin may "
        "be rejected because the energy or the displacement would become infinite.",
    )
    para(
        doc,
        "Students in later mechanical or electrical engineering courses meet J_{0} and J_{1} "
        "when they study circular membranes, coaxial cables, or heat flow in a cylinder. The "
        "same pattern appears in Legendre’s equation for problems on a sphere. In all of "
        "these examples the first mathematical step is the one practised in this report: "
        "classify the point, write a Frobenius series, and read the indicial roots [2], [8].",
    )
    para(
        doc,
        "Historically, the method belongs to the nineteenth-century theory of linear ODEs "
        "developed by Fuchs, Frobenius and others. Frobenius’s 1873 paper [1] is still the "
        "correct original reference. Ince [12] gives a careful classical account. I did not "
        "try to read the German paper in full, but I did check that the title, journal, "
        "volume and pages are as textbooks state them. That check is recorded in Appendix E.",
    )

    heading(doc, "8. Common Mistakes and Practical Advice")
    para(
        doc,
        "While preparing the examples I made, and then corrected, several mistakes that I "
        "now expect to see in my own exam script if I am careless.",
    )
    for line in [
        "Forgetting to classify the point. If the point is ordinary, Frobenius is unnecessary. If it is irregular, the method may fail.",
        "Losing a0 ≠ 0. The indicial equation comes from the lowest power and from a0 ≠ 0. If the lowest terms are mishandled, the roots are wrong.",
        "Index-shift errors. After substitution, every series must display the same power of x before coefficients are collected.",
        "Using the smaller root blindly in Case III. As Example 3 showed, the smaller root can lead to a contradiction.",
        "Omitting the logarithm in Case II. A repeated indicial root means that a second pure power series with the same r is not available.",
        "Stopping after one solution. The general solution of a second-order linear ODE needs two independent solutions.",
        "Mixing up xP and x²Q. The test for a regular singular point is easy, but only if the standard form is written correctly.",
    ]:
        p = doc.add_paragraph()
        set_spacing(p, before=2, after=3, line=260)
        p.paragraph_format.left_indent = Cm(0.4)
        add_runs(p, "• " + line, size=14, color=BODY)

    para(
        doc,
        "A short checklist that I now use is: box the indicial equation and the roots; name "
        "the case; write the recurrence; compute three or four coefficients; state the form "
        "of y_{2} even if there is no time to find every c_{n}. Examination mark schemes "
        "usually reward exactly those items [3], [10].",
        first=False,
    )
    add_picture(doc, FIG / "fig06_exam_roadmap.png", 6.0)
    caption(doc, "Figure 8. A practical order of work for a typical examination question.")

    heading(doc, "9. Discussion")
    para(
        doc,
        "Writing this report changed the way I look at series solutions. At the beginning I "
        "thought the Method of Frobenius was only “power series with an extra r”. After "
        "working the three cases I see that the extra r is the whole point: it records the "
        "leading behaviour that a Taylor series cannot see. The logarithm in Cases II and III "
        "then feels less mysterious. It is the same logarithm that already appears in the "
        "Euler equation when the characteristic roots repeat [6].",
    )
    para(
        doc,
        "I also realised that textbooks sometimes jump from the indicial roots to a named "
        "special function. Bessel functions are attractive, but they can distract from the "
        "method itself. I therefore kept Example 4 focused on the indicial roots and the "
        "series form, and used Figure 7 only to show that the series we compute is a genuine "
        "plotted function. The deeper identities belong to Watson [9] and to later "
        "engineering modules [7]. For the references, I relied on the books and the 1873 "
        "paper listed at the end, together with our classroom notes [13], and I checked "
        "the bibliographic details before submission.",
    )

    heading(doc, "10. Conclusion")
    para(
        doc,
        "The Method of Frobenius is the standard first-year technique for solving a linear "
        "second-order ODE near a regular singular point. One assumes a series of the form "
        "x^{r} Σ a_{n} x^{n}, determines r from the indicial equation, and then computes "
        "coefficients from a recurrence. The difference of the indicial roots decides whether "
        "the second solution is another pure series or a series multiplied by a logarithm. "
        "Euler’s equation is the model for this classification, and Bessel’s equation is the "
        "most important application that a student in computer technology engineering is "
        "likely to meet later.",
    )
    para(
        doc,
        "The worked examples in Section 5 cover the three cases. The figures were drawn to "
        "make the classification and the examination order of work easier to remember. The "
        "references listed below are real books and a real nineteenth-century paper; their "
        "details were checked before this report was printed. If I had more space, the next "
        "topics would be the hypergeometric equation and a fuller treatment of Bessel and "
        "Legendre functions. Those topics go beyond a first-year course, yet they all rest "
        "on the same foundation that this report has tried to explain.",
    )


def references(doc):
    heading(doc, "References")
    para(
        doc,
        "The items below are the sources actually used or checked while writing this report. "
        "Each entry includes the details needed to find the work in a library or online "
        "catalogue. In-text numbers such as [2] refer to this list. A short verification "
        "note for every item is given in Appendix E.",
        first=False,
    )
    refs = [
        "[1]  Frobenius, G. (1873). Ueber die Integration der linearen Differentialgleichungen durch Reihen. Journal für die reine und angewandte Mathematik, 76, 214–235. https://doi.org/10.1515/crll.1873.76.214",
        "[2]  Boyce, W. E., DiPrima, R. C., & Meade, D. B. (2017). Elementary Differential Equations and Boundary Value Problems (11th ed.). Hoboken, NJ: John Wiley & Sons. Chapter 5 (series solutions of second-order linear equations; regular singular points; Bessel’s equation in §5.7). ISBN 978-1-119-38164-8.",
        "[3]  Zill, D. G. (2018). A First Course in Differential Equations with Modeling Applications (11th ed.). Boston, MA: Cengage Learning. Chapter 6 (series solutions of linear equations; solutions about singular points; special functions). ISBN 978-1-305-96572-0.",
        "[4]  Coddington, E. A. (1989). An Introduction to Ordinary Differential Equations. New York, NY: Dover Publications. Unabridged reprint of the 1961 Prentice-Hall edition. Chapters on power series and singular points.",
        "[5]  Rainville, E. D., Bedient, P. E., & Bedient, R. E. (1997). Elementary Differential Equations (8th ed.). Upper Saddle River, NJ: Prentice Hall. (Earlier editions appeared with Macmillan.)",
        "[6]  Simmons, G. F. (1991). Differential Equations with Applications and Historical Notes (2nd ed.). New York, NY: McGraw-Hill. Historical remarks on Euler, Fuchs and Frobenius; later 3rd ed. CRC Press, 2016.",
        "[7]  Kreyszig, E. (2011). Advanced Engineering Mathematics (10th ed.). Hoboken, NJ: John Wiley & Sons. Chapter on series solutions and Bessel functions.",
        "[8]  Arfken, G. B., Weber, H. J., & Harris, F. E. (2013). Mathematical Methods for Physicists: A Comprehensive Guide (7th ed.). Waltham, MA: Academic Press. Chapter 14 (Bessel functions) and related special-function chapters.",
        "[9]  Watson, G. N. (1944). A Treatise on the Theory of Bessel Functions (2nd ed.). Cambridge, UK: Cambridge University Press. Classical reference for Jν and Yν.",
        "[10] Trench, W. F. (2013). Elementary Differential Equations. San Antonio, TX: Trinity University. Open textbook, Creative Commons BY-NC-SA. Faculty Authored and Edited Books & CDs, no. 8. https://digitalcommons.trinity.edu/mono/8  (Method of Frobenius also on LibreTexts.)",
        "[11] Lebl, J. (2024). Notes on Diffy Qs: Differential Equations for Engineers. Section 7.3, “Singular points and the method of Frobenius”. https://www.jirka.org/diffyqs/",
        "[12] Ince, E. L. (1956). Ordinary Differential Equations. New York, NY: Dover Publications. Reprint of the 1926 Longmans, Green edition. Classical account of regular singular points.",
        "[13] Classroom lecture notes on power series methods and regular singular points. Department of Mathematics, College of AL-hadaruh University, Academic Year 2025–2026.",
    ]
    for r in refs:
        p = doc.add_paragraph()
        set_spacing(p, before=2, after=6, line=252)
        p.paragraph_format.left_indent = Cm(1.0)
        p.paragraph_format.first_line_indent = Cm(-1.0)
        add_runs(p, r, size=13, color=BODY)


def appendices(doc):
    heading(doc, "Appendix A: Useful Formulae")
    heading(doc, "A.1 Standard form and classification")
    equation(doc, "y'' + P(x) y' + Q(x) y = 0")
    para(doc, "Ordinary point at x_{0}: P and Q analytic at x_{0}.", first=False)
    para(doc, "Regular singular point at x_{0}: (x − x_{0})P and (x − x_{0})^{2} Q analytic at x_{0}.", first=False)

    heading(doc, "A.2 Frobenius series")
    equation(doc, "y = Σ a_{n} x^{n+r} ,     a_{0} ≠ 0")
    equation(doc, "y' = Σ (n+r) a_{n} x^{n+r−1}")
    equation(doc, "y'' = Σ (n+r)(n+r−1) a_{n} x^{n+r−2}")

    heading(doc, "A.3 Indicial equation (about x = 0)")
    para(
        doc,
        "If the equation is written as x^{2} y'' + x p(x) y' + q(x) y = 0 with p, q analytic, then",
        first=False,
    )
    equation(doc, "r(r − 1) + p(0) r + q(0) = 0")

    heading(doc, "A.4 Second solution forms")
    para(doc, "Equal roots: y_{2} = y_{1} ln x + x^{r} Σ c_{n} x^{n}.", first=False)
    para(doc, "Roots differing by a positive integer (generic): y_{2} = C y_{1} ln x + x^{r_{2}} Σ c_{n} x^{n}.", first=False)
    para(doc, "Reduction of order: y_{2} = y_{1} ∫ exp(−∫ P dx) / y_{1}² dx.", first=False)

    heading(doc, "A.5 Euler equation reminder")
    equation(doc, "x^{2} y'' + A x y' + B y = 0")
    para(doc, "Try y = x^{r}. Then r(r − 1) + A r + B = 0.", first=False)
    para(doc, "If the roots are equal to r, then y_{1} = x^{r} and y_{2} = x^{r} ln x. This is the model for Case II of Frobenius.", first=False)

    heading(doc, "Appendix B: Additional Practice Problems")
    para(
        doc,
        "The following problems are suggested for further practice. They are written in the "
        "same style as typical homework questions. Solutions are not fully written out here, "
        "but each problem indicates what the student should look for. Similar exercises appear "
        "in [2, Ch. 5] and [3, Ch. 6].",
        first=False,
    )
    problems = [
        ("Problem B1.", "Show that x = 0 is a regular singular point of x^{2} y'' + 4x y' + (2 + x) y = 0 and find the indicial roots. Which case applies?"),
        ("Problem B2.", "Use the Method of Frobenius to find the first four nonzero terms of a solution of 2x^{2} y'' − x y' + (1 + x) y = 0 corresponding to the larger indicial root."),
        ("Problem B3.", "For the equation x y'' + (1 − x) y' − y = 0, identify the singularity at x = 0, find the indicial equation, and discuss whether both roots give a Frobenius series."),
        ("Problem B4.", "Explain, without heavy computation, why a repeated indicial root forces a logarithmic term into the second solution. Use the Euler equation as a model."),
        ("Problem B5.", "Consider Bessel’s equation with ν = 1/3, that is x^{2} y'' + x y' + (x^{2} − 1/9) y = 0. What are the indicial roots? Does Case I apply? Write the general form of the two Frobenius series."),
        ("Problem B6.", "True or false: If both indicial roots are positive, then every solution remains bounded as x → 0+. Give a short reason."),
    ]
    for title, text in problems:
        heading(doc, title)
        para(doc, text, first=False)

    heading(doc, "Appendix C: Sample Solution Outline for an Exam Question")
    para(
        doc,
        "Typical wording: “Show that x = 0 is a regular singular point of "
        "2x y'' + (1 + x) y' − 2y = 0. Find the indicial equation and the first three terms "
        "of the solution belonging to the larger root.” A safe outline is the following.",
        first=False,
    )
    outline = [
        "1) Divide by 2x to reach standard form and compute xP(x) and x^{2}Q(x). Conclude that x = 0 is a regular singular point.",
        "2) Assume y = Σ a_{n} x^{n+r}, a_{0} ≠ 0. Write y' and y''.",
        "3) Substitute and align powers of x.",
        "4) Extract the coefficient of the lowest power to get the indicial equation. Solve for r and identify the case.",
        "5) Write the recurrence for the larger root and compute a_{1}, a_{2}, a_{3} in terms of a_{0}.",
        "6) State y_{1} with those terms. If time remains, comment on the form of y_{2}.",
    ]
    for line in outline:
        rich(doc, line, size=14, indent=0.3)
    para(
        doc,
        "In marking schemes, the check of the singular point, the indicial equation, the "
        "recurrence, and the first terms are usually the items that carry the marks. A common "
        "way to lose marks is to start computing coefficients before the indicial roots are "
        "securely found. If the arithmetic for a_{3} becomes messy, it is better to present a "
        "clear recurrence and correct a_{1}, a_{2} than to guess a wrong a_{3}. Markers can "
        "award method marks when the process is visible.",
        first=False,
    )

    heading(doc, "Appendix D: Additional Notes on Worked Calculations")
    para(
        doc,
        "The notes below collect the intermediate algebra that is sometimes skipped in short "
        "textbook presentations. They support the examples in Section 5 and are meant for "
        "revision before an examination.",
        first=False,
    )

    heading(doc, "Note 1: Differentiation of a Frobenius Series")
    para(
        doc,
        "Let y = Σ a_{n} x^{n+r}. Because the exponent depends on n, differentiation acts "
        "only on the power of x:",
    )
    equation(doc, "d/dx [ a_{n} x^{n+r} ] = a_{n} (n+r) x^{n+r−1}")
    para(
        doc,
        "Summing over n gives the formula for y'. Differentiating again multiplies by the "
        "next falling factor (n+r−1) and reduces the power by one more unit. No term is lost "
        "at the beginning of the sum when r is not a positive integer, because n+r and "
        "n+r−1 need not vanish at n = 0. This is different from an ordinary power series, "
        "where the n = 0 term of y' is automatically zero.",
        first=False,
    )

    heading(doc, "Note 2: Why the Indicial Polynomial Reappears in the Recurrence")
    para(
        doc,
        "When all contributions to a general power x^{n+r} are collected, the coefficient of "
        "a_{n} usually contains the factor",
    )
    equation(doc, "F(n+r) = (n+r)(n+r−1) + p_{0} (n+r) + q_{0}")
    para(
        doc,
        "At n = 0 this is exactly F(r), the left-hand side of the indicial equation. For "
        "n ≥ 1, F(n+r) is typically nonzero for the larger root, and we may solve for a_{n}. "
        "If r_{2} = r_{1} − N with N a positive integer, then F(N + r_{2}) = F(r_{1}) = 0, so "
        "the coefficient of a_{N} vanishes and the recurrence cannot determine a_{N} in the "
        "usual way. That is the algebraic origin of Case III [1], [2], [11].",
        first=False,
    )

    heading(doc, "Note 3: Extended Calculation for Example 1")
    para(
        doc,
        "Returning to 2x y'' + y' − y = 0 with r = 0, the recurrence "
        "a_{n} = a_{n−1}/[n(2n−1)] can be iterated:",
    )
    equation(doc, "a_{n} = a_{0} / [ n! · (1·3·5 ··· (2n−1)) ]")
    para(
        doc,
        "The product of odd numbers 1·3·5 ··· (2n−1) equals (2n)! / (2^{n} n!). A natural "
        "guess is therefore a_{n} = a_{0} · 2^{n} n! / (2n)!. This guess works for n = 1 and "
        "n = 2, since it gives a_{1} = a_{0} and a_{2} = a_{0}/6. But for n = 3 it gives 1/15, "
        "while the recurrence gave a_{3} = a_{0}/90. So the guessed closed form is wrong. "
        "This is a useful reminder: patterns should be checked on several coefficients before "
        "they are trusted. For the report and for exams, writing the recurrence plus the first "
        "terms is safer than forcing an incorrect general term.",
        first=False,
    )

    heading(doc, "Note 4: Logarithmic Solutions")
    para(
        doc,
        "When a logarithm appears, the solution is still built from series. The function "
        "y_{1} is a Frobenius series, and the correction term x^{r} Σ c_{n} x^{n} is another "
        "series. The logarithm is an extra explicit factor multiplying y_{1}. Near x = 0+, "
        "ln x → −∞ slowly. If y_{1} behaves like x^{r} with r > 0, then y_{1} ln x still "
        "tends to 0. If r = 0, then y_{1} ln x behaves like ln x and becomes unbounded. If "
        "r < 0, the singularity is stronger. Physical problems often discard the more singular "
        "solution by a boundedness argument at the origin [7], [8].",
    )
    para(
        doc,
        "To compute the coefficients c_{n} by direct substitution, one inserts "
        "y = y_{1} ln x + Σ c_{n} x^{n+r} into the differential equation. Products involving "
        "y_{1}' ln x and y_{1}'' ln x cancel because y_{1} itself solves the ODE. What remains "
        "is an inhomogeneous linear equation for the series part, driven by derivatives of "
        "ln x. Equating coefficients then yields a recurrence for c_{n}. The calculation is "
        "longer than for y_{1}, which is why reduction of order is attractive when only a few "
        "terms are needed [5], [6].",
        first=False,
    )

    heading(doc, "Note 5: Changing the Expansion Point")
    para(
        doc,
        "If the regular singular point is at x = x_{0} rather than at 0, set t = x − x_{0} "
        "and rewrite the ODE in the variable t. Then apply Frobenius about t = 0. For "
        "example, if an equation has a regular singular point at x = 1, the substitution "
        "t = x − 1 moves that point to the origin. All formulae in Sections 3 and 4 remain "
        "valid with x replaced by t [2], [4]. A singular point at infinity is studied by "
        "setting z = 1/x and examining z = 0 in the transformed equation; that topic is "
        "usually left to a later course.",
    )

    heading(doc, "Note 6: A Second Full Example with Detailed Recurrence")
    para(
        doc,
        "Consider",
    )
    equation(doc, "x^{2} y'' + 4x y' + (2 + x) y = 0")
    para(
        doc,
        "Write the equation as x^{2} y'' + x p(x) y' + q(x) y = 0 with p(x) = 4 and "
        "q(x) = 2 + x. Both are analytic at 0, so x = 0 is a regular singular point. The "
        "indicial equation is",
        first=False,
    )
    equation(doc, "r(r − 1) + 4r + 2 = 0    ⇒    r^{2} + 3r + 2 = 0    ⇒    (r + 1)(r + 2) = 0")
    para(
        doc,
        "Thus r_{1} = −1 and r_{2} = −2. The difference is 1, so Case III applies. The larger "
        "root r = −1 gives a valid series. Substituting y = Σ a_{n} x^{n−1} and collecting "
        "terms produces a recurrence of the form F(n − 1) a_{n} + a_{n−1} = 0 for n ≥ 1, "
        "where F(ρ) = ρ(ρ − 1) + 4ρ + 2. Since F(n − 1) simplifies to n(n + 1), one finds",
        first=False,
    )
    equation(doc, "a_{n} = − a_{n−1} / [ n(n + 1) ]")
    para(
        doc,
        "With a_{0} = 1 we obtain a_{1} = −1/2, a_{2} = 1/12, a_{3} = −1/144. Hence",
        first=False,
    )
    equation(doc, "y_{1} = x^{−1} ( 1 − (1/2)x + (1/12)x^{2} − (1/144)x^{3} + … )")
    para(
        doc,
        "For r = −2 the dangerous step appears at n = 1, and one must check whether a second "
        "pure series exists or whether a logarithm is required. This example is recommended "
        "as extra practice because the algebra is similar to Example 3 but the powers are "
        "negative, so the solutions are singular at x = 0.",
        first=False,
    )

    heading(doc, "Note 7: One-Page Revision Summary")
    para(doc, "A. When to use Frobenius: expand about a regular singular point only.", first=False)
    para(doc, "B. Assumed form: y = x^{r} Σ a_{n} x^{n} , a_{0} ≠ 0.", first=False)
    para(doc, "C. Indicial equation: r(r − 1) + p_{0} r + q_{0} = 0.", first=False)
    para(doc, "D. Cases: (1) r_{1} − r_{2} not an integer → two series; (2) r_{1} = r_{2} → ln x in y_{2}; (3) r_{1} − r_{2} = N → larger root always works, smaller root may need ln x.", first=False)
    para(doc, "E. In the answer book write: classification of the point; assumed series; indicial roots and case; recurrence; first terms; general solution y = A y_{1} + B y_{2}.", first=False)

    heading(doc, "Appendix E: Source-check notes")
    para(
        doc,
        "This appendix records how each reference was checked. The aim is to avoid listing "
        "a book that does not exist, or a paper with the wrong year or pages. Bibliographic "
        "facts below were confirmed from publisher pages, library catalogues, or stable open "
        "copies.",
        first=False,
    )
    add_table(
        doc,
        ["Ref.", "What was checked", "Result"],
        [
            ["[1]", "Author, German title, journal, year, volume, pages, DOI",
             "Confirmed: Crelle 76 (1873), 214–235; DOI 10.1515/crll.1873.76.214; also EUDML 148221."],
            ["[2]", "Authors, 11th ed., Wiley, year, chapter on Frobenius",
             "Confirmed: Wiley 11th ed. 2017, ISBN 9781119381648; Ch. 5 series solutions, §5.7 Bessel."],
            ["[3]", "Author, 11th ed., Cengage, year, chapter",
             "Confirmed: Cengage 11th ed., copyright 2018, ISBN 9781305965720; Ch. 6 series / singular points."],
            ["[4]", "Dover reprint of Coddington 1961",
             "Confirmed: Dover 1989 reprint of the 1961 Prentice-Hall textbook. Real, widely cited."],
            ["[5]", "Rainville–Bedient 8th edition",
             "Confirmed: 8th ed. Prentice Hall, 1997. Earlier printings under Macmillan."],
            ["[6]", "Simmons 2nd ed. McGraw-Hill",
             "Confirmed: 2nd ed. 1991 McGraw-Hill. A 3rd ed. (CRC, 2016) also exists."],
            ["[7]", "Kreyszig 10th ed. Wiley",
             "Confirmed: 10th ed. 2011, Wiley. Standard engineering reference for Bessel series."],
            ["[8]", "Arfken–Weber–Harris 7th ed.",
             "Confirmed: Academic Press, 2013, 7th edition."],
            ["[9]", "Watson 2nd ed. Cambridge",
             "Confirmed: 2nd ed. 1944, Cambridge University Press. The classical Bessel treatise."],
            ["[10]", "Trench open textbook",
             "Confirmed: Trinity University Digital Commons, monograph no. 8, 2013, CC-BY-NC-SA."],
            ["[11]", "Lebl Diffy Qs §7.3",
             "Confirmed: https://www.jirka.org/diffyqs/ html section on Frobenius (accessed 2026)."],
            ["[12]", "Ince Dover reprint",
             "Confirmed: Dover 1956 reprint of the 1926 Longmans edition."],
            ["[13]", "Course notes",
             "Internal class notes for 2025–2026. Not a published book; listed only as a teaching source."],
        ],
    )
    caption(doc, "Table 2. Verification status of every source listed in the References.")
    para(
        doc,
        "College seal: the cover emblem is the official circular seal of Al-Hadara University "
        "College (كلية الحضارة الجامعة), EST. 2010, taken from the college website "
        "https://hadara.edu.iq/ (file hadara-white, media library, December 2025).",
        first=False,
    )


def main():
    for needed in [
        ASSETS / "hadara_college_seal.png",
        FIG / "fig01_point_classification.png",
        FIG / "fig04_bessel_j0_j1.png",
    ]:
        if not needed.exists():
            raise SystemExit(f"missing {needed}")
    doc = setup_document()
    cover(doc)
    front_matter(doc)
    body(doc)
    references(doc)
    appendices(doc)
    doc.save(OUT)
    words = 0
    for p in doc.paragraphs:
        words += len(p.text.split())
    print(f"saved {OUT}  paragraphs={len(doc.paragraphs)}  words≈{words}")


if __name__ == "__main__":
    main()
