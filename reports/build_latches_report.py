# -*- coding: utf-8 -*-
"""First-year Digital Systems report: latches and flip-flops."""
import os
from docx import Document
from docx.shared import Pt, Inches, Cm, Emu, RGBColor, Twips
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn, nsmap
from docx.oxml import OxmlElement

HERE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(HERE, "figures")
OUT = os.path.join(HERE, "Latches_and_FlipFlops_Digital_Memory_Report.docx")

NAVY = RGBColor(0x00, 0x33, 0x66)
BROWN = RGBColor(0x5C, 0x33, 0x17)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
NAVY_HEX = "003366"
HEAD_ROW = "003366"
ALT_ROW = "F4EBE3"
BOX_BLUE = "E8F1F8"
BOX_TAN = "F6EDE3"
GOLD_HEX = "8B4513"


def set_run_font(run, size=14, bold=False, italic=False, color=BROWN, name="Times New Roman"):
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
    for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(a), name)


def shade_cell(cell, hex_fill):
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), hex_fill)
    shd.set(qn("w:val"), "clear")
    tcPr.append(shd)


def set_cell_borders(cell, color="003366", sz="8"):
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    tcBorders = OxmlElement("w:tcBorders")
    for edge in ("top", "left", "bottom", "right"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), sz)
        el.set(qn("w:color"), color)
        tcBorders.append(el)
    tcPr.append(tcBorders)


def set_cell_text(cell, text, *, size=11, bold=False, color=BROWN, align="center"):
    cell.text = ""
    p = cell.paragraphs[0]
    p.alignment = {
        "center": WD_ALIGN_PARAGRAPH.CENTER,
        "left": WD_ALIGN_PARAGRAPH.LEFT,
        "justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
    }[align]
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.space_before = Pt(2)
    r = p.add_run(text)
    set_run_font(r, size=size, bold=bold, color=color)


def add_page_number(paragraph):
    run = paragraph.add_run()
    fld1 = OxmlElement("w:fldChar"); fld1.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText"); instr.set(qn("xml:space"), "preserve"); instr.text = " PAGE "
    fld2 = OxmlElement("w:fldChar"); fld2.set(qn("w:fldCharType"), "end")
    run._r.extend([fld1, instr, fld2])
    set_run_font(run, size=11, color=NAVY)


def setup():
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Inches(8.27)
    sec.page_height = Inches(11.69)
    sec.top_margin = Inches(0.9)
    sec.bottom_margin = Inches(0.85)
    sec.left_margin = Inches(0.95)
    sec.right_margin = Inches(0.95)

    st = doc.styles["Normal"]
    st.font.name = "Times New Roman"
    st.font.size = Pt(14)
    st.font.color.rgb = BROWN

    # header
    header = sec.header
    header.is_linked_to_previous = False
    hp = header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r = hp.add_run("Digital Systems  |  Latches and Flip-Flops  |  First Year")
    set_run_font(r, size=10, italic=True, color=NAVY)
    # thin line under header
    pPr = hp._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "12")
    bottom.set(qn("w:space"), "4")
    bottom.set(qn("w:color"), NAVY_HEX)
    pBdr.append(bottom)
    pPr.append(pBdr)

    footer = sec.footer
    footer.is_linked_to_previous = False
    fp = footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = fp.add_run("ABAS ARKAN KHALED   ·   College of AL-hadaruh University   ·   Page ")
    set_run_font(r, size=10, color=NAVY)
    add_page_number(fp)
    return doc


def H(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf = p.paragraph_format
    pf.space_before = Pt(12)
    pf.space_after = Pt(6)
    pf.line_spacing = 1.35
    r = p.add_run(text)
    set_run_font(r, size=16, bold=True, color=NAVY)
    # underline bar
    pPr = p._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "8")
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), "8B4513")
    pBdr.append(bottom)
    pPr.append(pBdr)
    return p


def P(doc, text, *, first=True):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf = p.paragraph_format
    pf.space_after = Pt(7)
    pf.line_spacing = 1.5
    if first:
        pf.first_line_indent = Cm(1.15)
    r = p.add_run(text)
    set_run_font(r, size=14, color=BROWN)
    return p


def C(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = p.paragraph_format
    pf.space_after = Pt(8)
    pf.space_before = Pt(2)
    pf.line_spacing = 1.15
    r = p.add_run(text)
    set_run_font(r, size=11, italic=True, color=NAVY)
    return p


def IMG(doc, name, caption, width=5.85):
    path = os.path.join(FIG, name)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(2)
    run = p.add_run()
    run.add_picture(path, width=Inches(width))
    C(doc, caption)


def box(doc, title, body, fill=BOX_BLUE):
    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = table.cell(0, 0)
    shade_cell(cell, fill)
    set_cell_borders(cell, NAVY_HEX, "10")
    cell.text = ""
    p1 = cell.paragraphs[0]
    p1.paragraph_format.space_after = Pt(2)
    r = p1.add_run(title)
    set_run_font(r, size=12, bold=True, color=NAVY)
    p2 = cell.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p2.paragraph_format.space_after = Pt(3)
    r2 = p2.add_run(body)
    set_run_font(r2, size=12, color=BROWN)
    doc.add_paragraph().paragraph_format.space_after = Pt(4)


def make_table(doc, headers, rows, col_w=None):
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True
    for j, h in enumerate(headers):
        cell = table.rows[0].cells[j]
        shade_cell(cell, HEAD_ROW)
        set_cell_borders(cell)
        set_cell_text(cell, h, size=11, bold=True, color=WHITE)
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            cell = table.rows[i + 1].cells[j]
            shade_cell(cell, ALT_ROW if i % 2 else "FFFFFF")
            set_cell_borders(cell)
            set_cell_text(cell, str(val), size=11, bold=False, color=BROWN)
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(6)
    return table


def PB(doc):
    doc.add_page_break()


def title_page(doc):
    for _ in range(2):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
    def line(text, size=14, bold=False, color=NAVY, after=4):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(after)
        p.paragraph_format.line_spacing = 1.25
        r = p.add_run(text)
        set_run_font(r, size=size, bold=bold, color=color)

    line("Ministry of Higher Education and Scientific Research", 14, True, NAVY, 2)
    line("College of AL-hadaruh University", 14, True, NAVY, 2)
    line("Department of Computer Technology Engineering", 14, False, BROWN, 16)
    line("A Course Report in Digital Systems", 13, False, BROWN, 10)
    line("Design and Implementation of Latches and Flip-Flops", 16, True, NAVY, 2)
    line("in Digital Memory Systems", 16, True, NAVY, 18)

    # info table
    info = doc.add_table(rows=5, cols=2)
    info.alignment = WD_TABLE_ALIGNMENT.CENTER
    data = [
        ("Prepared by", "ABAS ARKAN KHALED"),
        ("Year of study", "First year"),
        ("Course", "Digital Systems"),
        ("Supervisor", "Dr. Omar Abdel Rahman"),
        ("Academic year", "2025 / 2026"),
    ]
    for i, (a, b) in enumerate(data):
        shade_cell(info.cell(i, 0), BOX_BLUE)
        shade_cell(info.cell(i, 1), "FFFFFF")
        set_cell_borders(info.cell(i, 0))
        set_cell_borders(info.cell(i, 1))
        set_cell_text(info.cell(i, 0), a, size=12, bold=True, color=NAVY, align="left")
        set_cell_text(info.cell(i, 1), b, size=12, bold=True, color=BROWN, align="left")
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(18)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("The report is submitted as part of the Digital Systems module.")
    set_run_font(r, size=12, italic=True, color=BROWN)
    PB(doc)


def build():
    doc = setup()
    title_page(doc)

    H(doc, "Declaration")
    P(doc, "I declare that this report on latches and flip-flops was prepared by me for the Digital Systems course in the first year of Computer Technology Engineering. I used class notes, the laboratory sheets, and the textbooks listed at the end. I did not copy another student’s file. If a figure or a truth table follows a standard form from the lectures, I still wrote the explanation in my own words.")
    P(doc, "Date: ____________________     Signature: ____________________", first=False)

    H(doc, "Acknowledgement")
    P(doc, "I would like to thank Dr. Omar Abdel Rahman for the lectures on sequential circuits. The part about the difference between a latch and a flip-flop was not clear to me in the first week, and the extra examples on the board helped. I also thank the laboratory technician who showed us how to wire a 7474 dual D flip-flop without burning the LED. My classmates and I compared truth tables before the quiz, which saved me from mixing SR and JK.")
    box(doc, "A short note before the chapters",
        "I tried to write this report the same way I study: start from the one-bit cell, then move to registers and memory. The drawings are simplified on purpose. A real IC has more pins (VCC, GND, preset, clear), but the idea inside is still a latch or a flip-flop.")

    H(doc, "Abstract")
    P(doc, "This report studies latches and flip-flops as the basic memory elements in digital systems. Combinational circuits such as adders give an output that depends only on the present inputs. Sequential circuits also depend on what was stored before. That stored bit lives in a bistable cell. If the cell is level-sensitive we call it a latch. If it samples the input on a clock edge we call it a flip-flop.")
    P(doc, "I go through the SR latch, the gated D latch, and then the D, JK and T flip-flops. For each one I include a truth table or an excitation table, because that is what we are asked to fill in exams. After the devices themselves I show how they are put together as registers, shift registers, and a simple picture of one SRAM bit. Timing ideas (setup, hold, clock pulse width) are included because a circuit that is logically correct can still fail on the breadboard if the clock is too fast or the data arrives late.")
    P(doc, "The last chapters compare the devices, list mistakes I actually made in the lab, and collect the formulae and tables in an appendix. The aim is not to write a datasheet. The aim is to show that I can design, on paper, a one-bit memory cell and then explain how that cell becomes part of a larger memory system.")
    P(doc, "Keywords: latch; flip-flop; SR; D; JK; T; register; sequential circuit; setup time; digital memory.", first=False)

    IMG(doc, "fig01_memory_ladder.png",
        "Figure 1. How a single latch grows into registers and then into a memory system.")

    H(doc, "Contents")
    toc = [
        "1. Introduction",
        "2. Combinational Logic and Sequential Memory",
        "3. Latches",
        "    3.1 The SR latch",
        "    3.2 The gated SR latch and the D latch",
        "    3.3 Timing of a transparent latch",
        "4. Flip-Flops",
        "    4.1 From two latches to an edge-triggered D flip-flop",
        "    4.2 JK and T flip-flops",
        "    4.3 Excitation tables",
        "5. Timing Parameters in Real Circuits",
        "6. Gate-Level and IC Implementation",
        "7. Building Digital Memory from These Cells",
        "    7.1 Registers and shift registers",
        "    7.2 A simple view of an SRAM bit",
        "8. Comparison and Design Choices",
        "9. Laboratory Notes and Common Mistakes",
        "10. Conclusion",
        "References",
        "Appendix A. Collected Truth Tables",
        "Appendix B. Short Design Exercises",
    ]
    for item in toc:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.3
        r = p.add_run(item)
        set_run_font(r, size=13, color=BROWN)

    PB(doc)

    # ---- 1 ----
    H(doc, "1. Introduction")
    P(doc, "In the first weeks of Digital Systems we spent a long time on gates: AND, OR, NOT, NAND, XOR. Those gates are combinational. If I change an input, the output changes after a small delay, and that is all. There is no memory. Then the lecturer wrote a 1 on the board and said: “Now keep this 1 even if the input goes away.” That sentence is the start of sequential logic.")
    P(doc, "A computer, a calculator, even a simple traffic-light controller must remember something: the last count, the present state, the bit that was shifted in. The smallest useful memory is one bit. Engineers store that bit in a circuit that has two stable states. We call it bistable. Latches and flip-flops are the two families of bistable circuits taught at this level.")
    P(doc, "I chose this topic because it sits exactly between the gate chapter and the memory/register chapter. If I only memorise truth tables I can pass a quiz, but I still will not know why a RAM chip needs a latch-like cell and why a CPU program counter uses flip-flops. Writing the report forced me to connect those ideas.")
    box(doc, "What I mean by “implementation” in this report",
        "I am a first-year student, so implementation here means: (1) a gate diagram I can draw in an exam, (2) a truth/excitation table, (3) the 74xx IC we used in the lab, and (4) how several cells are connected to make a register. It does not mean a CMOS layout at transistor level, although I mention SRAM briefly.")

    make_table(doc,
               ["Question I asked myself", "Short answer used in this report"],
               [
                   ["What is stored?", "One binary bit: 0 or 1"],
                   ["Where is it stored?", "In a bistable latch or flip-flop"],
                   ["When does it change?", "Latch: while enable is active. Flip-flop: at a clock edge"],
                   ["Why do we care?", "Counters, registers, flags, RAM bits, FSMs"],
                   ["What can go wrong?", "Forbidden SR input, setup/hold fail, floating clock"],
               ])
    C(doc, "Table 1. The five questions that organise the rest of the chapters.")

    P(doc, "The rest of the report follows a simple path. Chapter 2 separates combinational from sequential circuits. Chapter 3 treats latches. Chapter 4 treats flip-flops. Chapter 5 is about time, not only logic. Chapter 6 looks at NAND/NOR builds and the ICs on our bench. Chapter 7 puts the cells into registers and a memory picture. Chapters 8 and 9 compare the devices and list lab mistakes. Chapter 10 closes the report.")

    # ---- 2 ----
    H(doc, "2. Combinational Logic and Sequential Memory")
    P(doc, "A combinational circuit can be written as Output = f(inputs). A sequential circuit is Output = f(inputs, present state), and the next state is also a function of the inputs and the present state. The present state is exactly the bits sitting in latches or flip-flops.")
    P(doc, "I like to think of a vending machine. The coin that was inserted one second ago is not an input any more, but the machine must still know that a coin is inside. That knowledge is state. Without a memory element the machine would “forget” the coin as soon as I remove my hand from the slot.")

    IMG(doc, "fig14_family_tree.png",
        "Figure 2. The family of one-bit sequential cells used in this course.")

    make_table(doc,
               ["Feature", "Combinational", "Sequential"],
               [
                   ["Depends on past values?", "No", "Yes"],
                   ["Needs a clock?", "No", "Usually yes (for flip-flops)"],
                   ["Typical example", "Full adder, decoder", "Counter, register, FSM"],
                   ["Basic building block", "Gate", "Latch / flip-flop"],
                   ["Hazard that worried me", "Glitch / static-1 hazard", "Race, forbidden state, metastability"],
               ])
    C(doc, "Table 2. Combinational versus sequential circuits, in the language of our lectures.")

    P(doc, "Sequential circuits are grouped into asynchronous and synchronous. A latch that follows an enable signal is closer to the asynchronous side, because the output can change at any time while the enable is high. A flip-flop that waits for a clock edge is synchronous. Almost every digital system we draw after this chapter is synchronous, because it is easier to debug: everything moves together on the clock.")
    box(doc, "Exam wording that used to confuse me",
        "Lecturers say “memory element”, “bistable”, “latch”, and “flip-flop”. In this report I use latch for level-sensitive cells and flip-flop for edge-sensitive cells. Some old books call a gated D latch a “level-triggered flip-flop”. I avoid that name so the tables stay consistent.")

    # ---- 3 ----
    H(doc, "3. Latches")
    P(doc, "A latch is a level-sensitive memory. While the control input (sometimes called Enable, Gate, or Clock even if it is not a real system clock) is active, the output can follow the data. When the control input is inactive, the last value is held. That “hold” behaviour is the whole point.")

    H(doc, "3.1 The SR latch")
    P(doc, "The SR latch is the first sequential circuit we built from two NOR gates (some sheets use NAND and active-low inputs S' and R'). S means Set. R means Reset. If I put S = 1 and R = 0, the output Q becomes 1 and stays 1 after S returns to 0. If I put R = 1 and S = 0, Q becomes 0. If S = R = 0, nothing new happens: the latch holds.")
    P(doc, "The ugly case is S = R = 1. With NOR gates both outputs are forced to 0, so Q and Q' are no longer complements. When I release both inputs, the next state is a race. I do not know if the latch will settle to 0 or 1. In a report this is called the forbidden or invalid condition. In the lab it is the moment the LED looks “confused”.")

    IMG(doc, "fig02_sr_latch.png",
        "Figure 3. Cross-coupled NOR SR latch. The feedback wires are what store the bit.")

    make_table(doc,
               ["S", "R", "Q (next)", "Comment"],
               [
                   ["0", "0", "Q (no change)", "Hold / memory"],
                   ["0", "1", "0", "Reset"],
                   ["1", "0", "1", "Set"],
                   ["1", "1", "Invalid", "Forbidden for NOR SR"],
               ])
    C(doc, "Table 3. Characteristic table of a NOR SR latch.")

    P(doc, "The feedback is easy to miss when drawing quickly. Each NOR output is an input of the other NOR. That loop is the memory. If I cut the loop, I only have two separate gates and the bit is gone. I write this because in my first sketch I forgot one feedback wire and then could not explain why the circuit stored anything.")

    H(doc, "3.2 The gated SR latch and the D latch")
    P(doc, "An ungated SR latch reacts the moment S or R becomes 1. In a system we usually want to choose the time of writing. So we add an Enable. Two AND gates in front of S and R give a gated SR latch. Writing happens only when Enable = 1.")
    P(doc, "The gated SR still has the forbidden input if someone puts S = R = 1 while Enable is 1. The D latch removes that problem in a simple way: we use one data pin D, and we feed R from NOT D. Then S and R can never be 1 together. When Enable = 1, Q follows D. When Enable = 0, Q holds. This is the latch I would actually put in a datapath if I needed a transparent memory.")

    IMG(doc, "fig03_d_latch.png",
        "Figure 4. Gated D latch. The inverter on D is what kills the SR forbidden case.")

    make_table(doc,
               ["EN", "D", "Q (next)", "What I say in words"],
               [
                   ["0", "0", "Q", "Hold (D is ignored)"],
                   ["0", "1", "Q", "Hold (D is ignored)"],
                   ["1", "0", "0", "Transparent: write 0"],
                   ["1", "1", "1", "Transparent: write 1"],
               ])
    C(doc, "Table 4. D-latch characteristic table.")

    H(doc, "3.3 Timing of a transparent latch")
    P(doc, "Logic tables are not enough. I learned this when I drew a waveform in the tutorial and put Q changing in the middle of Enable = 0. That is wrong. Q may change only in the window where Enable is high, and it should freeze as soon as Enable falls, keeping the value of D that was present at that falling instant (ignoring delay).")

    IMG(doc, "fig04_d_latch_timing.png",
        "Figure 5. Waveforms of a D latch. Shaded intervals are the transparent windows.")

    P(doc, "Transparency is useful and dangerous. It is useful because a latch can pass a bit with less delay than a flip-flop in some datapaths (this is mentioned in more advanced books on time borrowing). It is dangerous in first-year designs because if two latches are both open, a bit can race through several stages in one enable pulse. That is why the course quickly moves to edge-triggered flip-flops for counters and state machines.")
    box(doc, "Hold condition in one line",
        "For a D latch: if EN = 0, Q+ = Q. For an SR latch: if S = R = 0, Q+ = Q. If I cannot write the hold row, I have not yet understood memory.")

    PB(doc)

    # ---- 4 ----
    H(doc, "4. Flip-Flops")
    P(doc, "A flip-flop is an edge-sensitive one-bit memory. The data is sampled when the clock rises (or falls, depending on the triangle on the symbol). Between edges the output stays. This is the behaviour we want in a synchronous digital system: all registers update together.")

    H(doc, "4.1 From two latches to an edge-triggered D flip-flop")
    P(doc, "The construction that finally made sense to me is master–slave. Two D latches are placed in series. The master sees CLK. The slave sees CLK inverted. While the clock is high the master is transparent and the slave is closed, so the output Q does not yet change. When the clock falls, the master closes (freezing D) and the slave opens, copying that frozen bit to Q. From the outside it looks as if Q changed on the clock edge.")

    IMG(doc, "fig05_master_slave.png",
        "Figure 6. Master–slave D flip-flop built from two latches with opposite enables.")

    P(doc, "Modern CMOS chips use more clever edge-triggered circuits, but for the exam the master–slave picture is enough. The symbol is a box with D, CLK (triangle), Q and Q'. Sometimes there are PR (preset) and CLR (clear) pins. Those pins force Q to 1 or 0 without waiting for the clock. On the 7474 they are active low, which I forgot once, so the output stayed stuck at 0 until I tied them to +5 V through the correct level.")

    IMG(doc, "fig06_edge_timing.png",
        "Figure 7. Positive-edge D flip-flop waveforms. Dashed lines mark the sampling edges.")

    make_table(doc,
               ["CLK edge", "D just before the edge", "Q after the edge"],
               [
                   ["Rising", "0", "0"],
                   ["Rising", "1", "1"],
                   ["No edge (CLK stays 0 or 1)", "0 or 1", "Q unchanged"],
               ])
    C(doc, "Table 5. Characteristic behaviour of a positive-edge D flip-flop.")

    H(doc, "4.2 JK and T flip-flops")
    P(doc, "The JK flip-flop has two data inputs. It can hold, reset, set, or toggle. Toggle means Q becomes NOT Q. That last mode is the reason JK appears in counter chapters. If I never need toggle I can just use D, which is simpler. Still, JK is in the syllabus, so I include it.")

    IMG(doc, "fig07_jk_symbol.png",
        "Figure 8. JK flip-flop symbol and the four combinations of J and K.")

    make_table(doc,
               ["J", "K", "Q+", "Name of the action"],
               [
                   ["0", "0", "Q", "Hold"],
                   ["0", "1", "0", "Reset"],
                   ["1", "0", "1", "Set"],
                   ["1", "1", "Q'", "Toggle"],
               ])
    C(doc, "Table 6. JK characteristic table (values sampled at the active clock edge).")

    P(doc, "A T flip-flop is a JK with J = K = T, or a D flip-flop with D = T XOR Q. If T = 0 it holds. If T = 1 it toggles. Tie T to 1 and you have a divide-by-two: Q is a square wave at half the clock frequency. Two such bits in series make a 2-bit binary counter, four bits make a 4-bit counter, and so on. This is the first “memory system” that feels like a real digital machine to me.")

    IMG(doc, "fig08_t_ff.png",
        "Figure 9. T flip-flop used as a frequency divider / counter bit.")

    H(doc, "4.3 Excitation tables")
    P(doc, "A characteristic table answers: given the inputs, what is Q next? An excitation table answers the opposite: I know Q now and I know the Q I want next, so what input must I apply? This is what we need when we design a counter or a state machine from flip-flops.")

    make_table(doc,
               ["Q", "Q+", "D input needed"],
               [
                   ["0", "0", "0"],
                   ["0", "1", "1"],
                   ["1", "0", "0"],
                   ["1", "1", "1"],
               ])
    C(doc, "Table 7. Excitation table of a D flip-flop. It is almost too simple: D = Q+.")

    make_table(doc,
               ["Q", "Q+", "J", "K"],
               [
                   ["0", "0", "0", "X"],
                   ["0", "1", "1", "X"],
                   ["1", "0", "X", "1"],
                   ["1", "1", "X", "0"],
               ])
    C(doc, "Table 8. Excitation table of a JK flip-flop. X means “don’t care”.")

    P(doc, "The X entries are useful. They let the Karnaugh map become smaller. I used to think don’t-care meant “broken”. It only means that either 0 or 1 will produce the transition I want, so I can pick the value that makes the combinational logic cheaper.")
    box(doc, "Characteristic equation (as written in class)",
        "D flip-flop:  Q+ = D.    T flip-flop:  Q+ = T XOR Q.    JK flip-flop:  Q+ = J Q' + K' Q.    I check these on a few rows of the table before I trust my homework.")

    PB(doc)

    # ---- 5 ----
    H(doc, "5. Timing Parameters in Real Circuits")
    P(doc, "On paper a flip-flop is perfect. On the bench it needs time. Three names appear on every datasheet we were shown: setup time tsu, hold time th, and clock pulse width. Setup time is how long D must be stable before the active edge. Hold time is how long D must stay stable after the edge. If I violate them, Q may be wrong, or the cell may sit in an in-between voltage called metastability.")

    IMG(doc, "fig09_setup_hold.png",
        "Figure 10. Setup window before the edge and hold window after the edge.")

    make_table(doc,
               ["Parameter", "Meaning in my words", "If I ignore it"],
               [
                   ["tsu  setup", "D must arrive early enough", "Wrong bit, or random bit"],
                   ["th  hold", "D must not change too soon after the edge", "Wrong bit in the same cycle"],
                   ["tcw  pulse width", "Clock high/low time not too short", "Flip-flop does not catch the edge"],
                   ["tpd  clock-to-Q", "Delay from edge until Q is valid", "Next stage may miss setup"],
                   ["fmax", "Fastest clock the chip allows", "Circuit works in simulation, fails in lab"],
               ])
    C(doc, "Table 9. Timing words that appear in datasheets and in viva questions.")

    P(doc, "Metastability sounds dramatic. In the lab with LEDs I may only see a flicker. Inside a CPU it can mean one register file gets a 1 and another gets a 0 for the same event. The usual student-level advice is: do not drive a flip-flop data pin from an unsynchronised push-button without a synchroniser (two flip-flops in series). I mention this because our first clock was a bouncing switch, and the counter jumped by more than one.")
    box(doc, "A number from a typical 74HC74 sheet (order of magnitude only)",
        "Setup is a few nanoseconds, hold is often near 0 ns or a fraction of a nanosecond, and clock-to-Q is a few nanoseconds. Our breadboard wires are slower than that, so the lesson is the idea, not the exact number. Always read the sheet of the IC you actually inserted.")

    # ---- 6 ----
    H(doc, "6. Gate-Level and IC Implementation")
    P(doc, "Implementation, for this course, starts with gates. An SR latch is two NOR gates, or two NAND gates with active-low inputs. A D latch adds AND (or NAND) control and one inverter. A master–slave D flip-flop is two D latches and one inverter on the clock. JK can be built from a D flip-flop with extra gates: D = J Q' + K' Q.")
    P(doc, "In the laboratory we do not solder NOR gates one by one if a 74-series chip already contains the flip-flop. Table 10 is the list I keep on the last page of my notebook.")

    make_table(doc,
               ["IC (TTL / CMOS family)", "What is inside", "What I used it for"],
               [
                   ["7474 / 74HC74", "Dual D flip-flop, preset & clear", "Registers, debounced flags"],
                   ["7476 / 74LS76", "Dual JK flip-flop", "Toggle / small counters"],
                   ["7475", "4-bit bistable latch", "Holding a nibble"],
                   ["74373", "Octal D latch, 3-state", "Bus-style holding"],
                   ["74374", "Octal D flip-flop, 3-state", "Synchronous register on a bus"],
                   ["74194", "4-bit bidirectional shift register", "Shift left / right experiments"],
               ])
    C(doc, "Table 10. Laboratory ICs that already implement the cells of this report.")

    P(doc, "Power pins matter. VCC is usually pin 14 on a 14-pin 74LS chip and pin 16 on a 16-pin chip, GND is the opposite corner. If I forget GND, the logic levels float and the LED lies. Active-low preset and clear must be tied high if unused. I lost half a lab hour on that. It is not a theoretical issue; it is implementation.")

    IMG(doc, "fig15_lab_chain.png",
        "Figure 11. The chain we actually wire: switch, IC, LED. Clock may be a 555 or a button.")

    P(doc, "When the report title says “design”, I understand the paper design: choose D or JK, write the excitation table, draw the next-state gates, then check timing in words (is there one clock? are unused async pins tied?). When it says “implementation”, I understand the gate diagram plus the IC pin habit above. A full VLSI layout is not required in year one, and I will not pretend I did one.")

    # ---- 7 ----
    H(doc, "7. Building Digital Memory from These Cells")
    P(doc, "One flip-flop is one bit. Memory systems are many bits arranged so that we can write and read them in a controlled way. The arrangements taught after the flip-flop chapter are registers, shift registers, and, in a lighter way, RAM.")

    H(doc, "7.1 Registers and shift registers")
    P(doc, "If four D flip-flops share the same clock and each has its own D input, I have a 4-bit parallel register. On one edge the whole nibble is captured. This is how a processor holds an instruction or a data word for one cycle. The program counter is a register plus increment logic. Flags such as Zero and Carry are often single flip-flops.")

    IMG(doc, "fig10_register4.png",
        "Figure 12. A 4-bit register: four D flip-flops, one shared clock.")

    P(doc, "If I connect Q of one flip-flop to D of the next, I get a shift register. Each clock edge moves the bit one position. Serial-in serial-out (SISO) is the simplest. Parallel-in serial-out (PISO) is how some kits send a byte to a single wire. Serial-in parallel-out (SIPO) is how a string of bits becomes a word on LEDS. These are still “memory systems”: the bits are stored, they just walk.")

    IMG(doc, "fig11_shift_reg.png",
        "Figure 13. Four-bit SISO shift register. One new bit enters on each rising edge.")

    make_table(doc,
               ["Block", "How the bits are written", "Typical use in this course"],
               [
                   ["Parallel register", "All bits on one edge", "Hold a result, PC, IR"],
                   ["SISO shift register", "One bit per edge", "Delay line, serial comms demo"],
                   ["SIPO", "Serial in, parallel out", "Drive a row of LEDs"],
                   ["PISO", "Parallel in, serial out", "Send a nibble down one wire"],
                   ["Binary counter", "Toggles by position", "Count events, make a clock divider"],
               ])
    C(doc, "Table 11. Memory blocks built from flip-flops in first-year work.")

    H(doc, "7.2 A simple view of an SRAM bit")
    P(doc, "Static RAM is closer to a latch than to an edge-triggered flip-flop. The textbook picture is two inverters in a loop (that is the bistable) and two access transistors controlled by a word line. When the word line is 0, the loop is isolated and the bit is stored, like a latch with enable off. When the word line is 1, the bit lines are connected and we can read or overwrite the cell.")

    IMG(doc, "fig12_sram_idea.png",
        "Figure 14. Student-level picture of one SRAM bit: latch plus access devices.")

    P(doc, "I am careful not to over-claim. I have not fabricated SRAM. I have only connected the idea: RAM density wants a small latch-like cell, while a CPU pipeline wants a robust edge-triggered register. DRAM is different again (a capacitor, not a latch) and is outside this report except to say it is not a flip-flop. The title of the report says “in digital memory systems”, so the honest map is: flip-flops for registers, latches for some bus holds and for the SRAM idea, DRAM mentioned only as a neighbour.")
    box(doc, "Register file versus RAM, in one paragraph",
        "A register file is a small set of registers inside the CPU, built from flip-flops, fast, few bits. RAM is a large array of latch-like or capacitor cells, addressed by decoders. Both store bits. They are not the same circuit, but they sit on the same ladder shown in Figure 1.")

    PB(doc)

    # ---- 8 ----
    H(doc, "8. Comparison and Design Choices")
    P(doc, "If an exam asks “which device?”, I use a short decision list. Need transparency? Latch. Need a synchronous counter or FSM? Flip-flop. Need toggle? T or JK. Need the simplest excitation table? D. Need to hold a bus value while Enable is low? 74373 latch. Need a clocked pipeline register? 74374 or 7474.")

    IMG(doc, "fig13_compare_bars.png",
        "Figure 15. Informal scores I used while revising: where each device shows up.")

    make_table(doc,
               ["Device", "Sensitive to", "Forbidden input?", "Best first-year use"],
               [
                   ["SR latch", "Levels of S,R", "Yes (S=R=1 NOR)", "Teaching feedback / hold"],
                   ["D latch", "Enable level", "No", "Transparent hold"],
                   ["D flip-flop", "Clock edge", "No", "Registers, FSM state"],
                   ["JK flip-flop", "Clock edge", "No", "Counters, toggle"],
                   ["T flip-flop", "Clock edge", "No", "Divide-by-2, binary count"],
               ])
    C(doc, "Table 12. Side-by-side comparison used as a revision sheet.")

    P(doc, "Power and area are discussed in later courses. At our level I only note that a flip-flop is “heavier” than a latch (two latches inside the master–slave story), so large RAM is not built from 7474 chips. That would be huge and hot. The design choice follows the job: random access of thousands of bits versus a handful of fast architectural registers.")
    P(doc, "Noise margins and logic families also affect implementation. TTL 74LS and CMOS 74HC do not like floating inputs. CMOS inputs must be tied. Mixing 5 V and 3.3 V without care is another way to get “the truth table is correct but the hardware is not”. I keep this in the comparison chapter because a paper design that ignores the family can fail the implementation part of a lab exam.")

    # ---- 9 ----
    H(doc, "9. Laboratory Notes and Common Mistakes")
    P(doc, "This chapter is the least “textbook” on purpose. These are problems I hit, or saw on the next bench.")
    make_table(doc,
               ["What went wrong", "Why", "What I do now"],
               [
                   ["LED always on", "CLR pin left floating (active low)", "Tie unused /CLR and /PR to VCC"],
                   ["Counter skips codes", "Bouncing push-button clock", "Use 555 or a debounced switch"],
                   ["SR output both 0", "Pressed Set and Reset together", "Never allow S=R=1; prefer D latch"],
                   ["Q changes without clock", "Wired a latch, thought it was a FF", "Check the IC number: 373 vs 374"],
                   ["Random power-up Q", "No reset network", "Add a power-on clear if the state matters"],
                   ["Chip warm / dead", "5 V on a pin backwards", "Orient notch, measure VCC–GND first"],
               ])
    C(doc, "Table 13. Faults from the sequential-logic labs.")

    P(doc, "Simulation (if the department PC has a simple logic simulator) is useful before wiring. I still draw the waveform by hand once, because the exam has no simulator. Hand waveforms also show whether I secretly treated a flip-flop like a latch.")
    box(doc, "Checklist I now keep on the last lab page",
        "1) Identify latch vs flip-flop.  2) Mark the active clock edge.  3) Tie unused async pins.  4) Confirm VCC/GND.  5) One LED per Q with a resistor.  6) Write the hold row of the table before applying power.")

    P(doc, "I also learned to label Q and Q' on the breadboard with tape. After twenty wires they look the same. Sequential labs fail from wiring more often than from not knowing the truth table. Implementation is mostly discipline.")

    # ---- 10 ----
    H(doc, "10. Conclusion")
    P(doc, "Latches and flip-flops are small circuits with a large job: they remember one bit. A latch remembers while an enable level is off, and it is transparent while the enable is on. A flip-flop remembers between clock edges and updates when the edge arrives. SR taught me feedback and the forbidden state. D taught me a clean data pin. JK and T taught me toggle and counting. Registers and shift registers taught me that memory systems are organised collections of these cells. SRAM, even in a simplified drawing, taught me that large memory prefers a latch-style loop rather than a heavy edge-triggered block.")
    P(doc, "If I have to keep only three sentences for the exam, they are these. First, sequential logic needs a bistable cell. Second, choose a latch for level control and a flip-flop for edge control. Third, a correct table is not enough; setup, hold, and pin tying decide whether the hardware agrees with the table.")
    P(doc, "The report is limited to first-year depth. I did not measure nanoseconds with an oscilloscope, and I did not layout a silicon bit cell. I did connect the lecture, the tables, the 74-series parts, and the idea of a digital memory system. That was the assignment.")

    H(doc, "References")
    refs = [
        "[1]  M. Morris Mano and Michael D. Ciletti, Digital Design, Pearson. (SR, D, JK, T chapters and registers.)",
        "[2]  Thomas L. Floyd, Digital Fundamentals, Pearson. (Waveforms, ICs, and timing diagrams in a student style.)",
        "[3]  Ronald J. Tocci, Neal S. Widmer and Gregory L. Moss, Digital Systems: Principles and Applications, Pearson.",
        "[4]  Lecture notes and laboratory sheets, Digital Systems, Department of Computer Technology Engineering, College of AL-hadaruh University, 2025–2026.",
        "[5]  Texas Instruments, 74HC74 Dual D-type flip-flop datasheet (setup, hold, pinout).",
        "[6]  Texas Instruments, SN7475 / SN74373 latch datasheets (for comparing latch ICs with flip-flop ICs).",
        "[7]  Class tutorial problems on excitation tables and asynchronous inputs (preset/clear).",
    ]
    for ref in refs:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(5)
        p.paragraph_format.line_spacing = 1.3
        r = p.add_run(ref)
        set_run_font(r, size=13, color=BROWN)

    PB(doc)
    H(doc, "Appendix A. Collected Truth Tables")
    P(doc, "I put the tables again here so I can revise from the last pages without turning back. Values for flip-flops are understood to be sampled at the active clock edge.")

    make_table(doc, ["Device", "Inputs", "Q+", "Notes"],
               [
                   ["NOR SR latch", "S=0,R=0", "Q", "Hold"],
                   ["NOR SR latch", "S=0,R=1", "0", "Reset"],
                   ["NOR SR latch", "S=1,R=0", "1", "Set"],
                   ["NOR SR latch", "S=1,R=1", "Invalid", "Do not use"],
                   ["D latch", "EN=0, D=X", "Q", "Hold"],
                   ["D latch", "EN=1, D=0", "0", "Transparent 0"],
                   ["D latch", "EN=1, D=1", "1", "Transparent 1"],
                   ["D FF", "D=0", "0", "At edge"],
                   ["D FF", "D=1", "1", "At edge"],
                   ["JK FF", "J=K=0", "Q", "Hold"],
                   ["JK FF", "J=0,K=1", "0", "Reset"],
                   ["JK FF", "J=1,K=0", "1", "Set"],
                   ["JK FF", "J=K=1", "Q'", "Toggle"],
                   ["T FF", "T=0", "Q", "Hold"],
                   ["T FF", "T=1", "Q'", "Toggle"],
               ])
    C(doc, "Table 14. One-page revision of all characteristic behaviours.")

    make_table(doc, ["Needed change Q → Q+", "D", "T", "J", "K"],
               [
                   ["0 → 0", "0", "0", "0", "X"],
                   ["0 → 1", "1", "1", "1", "X"],
                   ["1 → 0", "0", "1", "X", "1"],
                   ["1 → 1", "1", "0", "X", "0"],
               ])
    C(doc, "Table 15. Excitation summary for D, T and JK. This is the table I actually use in counter design.")

    H(doc, "Appendix B. Short Design Exercises")
    P(doc, "These are not full solutions. They are the exercises I would give myself the night before the test. Each one uses a device from the report.")
    make_table(doc,
               ["No.", "Task", "Device I would start with"],
               [
                   ["B1", "Hold a nibble when LOAD=0, take new data when LOAD=1 (level)", "4-bit D latch (7475/373)"],
                   ["B2", "Capture a nibble only on a rising clock", "4 × D FF (2 × 7474)"],
                   ["B3", "Divide 1 kHz TTL clock down to 125 Hz", "Three T FFs in series (÷8)"],
                   ["B4", "Mod-6 counter 0–5 then repeat", "JK or D FFs + combinational reset/logic"],
                   ["B5", "Shift a start bit through 4 LEDs", "SIPO shift register (D FFs chained)"],
                   ["B6", "Avoid S=R=1 on an SR teaching board", "Replace with D latch or add a lockout gate"],
               ])
    C(doc, "Table 16. Mini design prompts linked to the chapters.")

    P(doc, "For B3, each T flip-flop with T = 1 halves the frequency. 1000 Hz → 500 → 250 → 125 Hz. I would still draw the waveform for two cycles so I do not mix rising-edge with falling-edge chips. For B4 I would first write the state list 000,001,010,011,100,101, then fill a JK excitation table for each bit, then simplify. That procedure is the practical end of this topic: the memory cells are the flip-flops; the “system” is the way they are clocked and connected.")
    box(doc, "Final laboratory sentence",
        "If the LEDs match Table 14, and the clock is clean, the memory cell is doing its job. If they do not, I check power, unused pins, and whether I accidentally used a latch in a flip-flop experiment before I blame the theory.")

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(16)
    r = p.add_run("End of report")
    set_run_font(r, size=14, italic=True, color=NAVY)

    doc.save(OUT)
    print("saved", OUT)


if __name__ == "__main__":
    build()
