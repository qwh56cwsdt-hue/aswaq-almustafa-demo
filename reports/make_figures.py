# -*- coding: utf-8 -*-
"""Simple educational diagrams for the latches/flip-flops report."""
import os
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Circle, Rectangle, Polygon
import numpy as np

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figures")
os.makedirs(OUT, exist_ok=True)

NAVY = "#003366"
GOLD = "#8B4513"
TEAL = "#1F6F8B"
RED = "#B22222"
GREEN = "#2E7D32"
BG = "#F7F4EE"
BOX = "#E8F1F8"
BOX2 = "#F4E6D4"


def save(fig, name):
    path = os.path.join(OUT, name)
    fig.savefig(path, dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("wrote", path)


def gate_box(ax, x, y, w, h, text, fc=BOX):
    r = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.03,rounding_size=0.08",
                       linewidth=1.6, edgecolor=NAVY, facecolor=fc)
    ax.add_patch(r)
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center",
            fontsize=10, color=NAVY, fontweight="bold", fontfamily="DejaVu Sans")


def arrow(ax, x1, y1, x2, y2):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle="-|>", color=NAVY, lw=1.5))


def fig_memory_ladder():
    fig, ax = plt.subplots(figsize=(8.2, 3.4))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 4)
    ax.axis("off")
    ax.set_title("From a single bit to a memory system", color=NAVY, fontsize=12, pad=8)
    items = [
        (0.3, "Latch\n(level)", BOX),
        (2.3, "Flip-flop\n(edge)", "#DCEBFA"),
        (4.3, "Register\n(n bits)", BOX2),
        (6.3, "Register\nfile", "#E3F2E6"),
        (8.3, "RAM /\nCPU memory", "#F8E0E0"),
    ]
    for x, t, c in items:
        gate_box(ax, x, 1.15, 1.6, 1.7, t, c)
    for x in (1.9, 3.9, 5.9, 7.9):
        arrow(ax, x, 2.0, x + 0.38, 2.0)
    ax.text(5, 0.35, "Each block is built from the one on its left.", ha="center",
            color=GOLD, fontsize=9)
    save(fig, "fig01_memory_ladder.png")


def fig_sr_latch():
    fig, ax = plt.subplots(figsize=(8.0, 4.0))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 5)
    ax.axis("off")
    ax.set_title("Cross-coupled NOR SR latch (level-sensitive)", color=NAVY, fontsize=12)
    gate_box(ax, 3.4, 2.85, 2.3, 1.15, "NOR", "#F8D7DA")
    gate_box(ax, 3.4, 0.85, 2.3, 1.15, "NOR", "#F8D7DA")
    ax.text(1.1, 3.75, "S", fontsize=13, color=NAVY, fontweight="bold")
    ax.text(1.1, 1.15, "R", fontsize=13, color=NAVY, fontweight="bold")
    arrow(ax, 1.5, 3.7, 3.35, 3.5)
    arrow(ax, 1.5, 1.2, 3.35, 1.25)
    # feedback
    ax.plot([5.7, 7.1, 7.1, 3.2, 3.2], [3.42, 3.42, 0.5, 0.5, 1.15], color=NAVY, lw=1.5)
    ax.plot([5.7, 7.5, 7.5, 3.2, 3.2], [1.42, 1.42, 4.35, 4.35, 3.7], color=NAVY, lw=1.5)
    ax.annotate("", xy=(3.2, 1.15), xytext=(3.2, 0.7),
                arrowprops=dict(arrowstyle="-|>", color=NAVY, lw=1.5))
    ax.annotate("", xy=(3.2, 3.7), xytext=(3.2, 4.15),
                arrowprops=dict(arrowstyle="-|>", color=NAVY, lw=1.5))
    ax.text(7.7, 3.35, "Q", fontsize=13, color=GREEN, fontweight="bold")
    ax.text(7.9, 1.35, "Q'", fontsize=13, color=RED, fontweight="bold")
    ax.text(5, 0.18, "Forbidden input: S = R = 1  (both outputs try to be 0)", ha="center",
            color=RED, fontsize=9)
    save(fig, "fig02_sr_latch.png")


def fig_d_latch():
    fig, ax = plt.subplots(figsize=(8.2, 3.6))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 4.4)
    ax.axis("off")
    ax.set_title("Gated D latch (transparent while Enable = 1)", color=NAVY, fontsize=12)
    gate_box(ax, 1.6, 1.55, 1.5, 1.1, "NOT", "#F4E6D4")
    gate_box(ax, 3.7, 2.45, 1.7, 1.0, "AND", "#E3F2E6")
    gate_box(ax, 3.7, 0.7, 1.7, 1.0, "AND", "#E3F2E6")
    gate_box(ax, 6.2, 1.35, 2.0, 1.5, "SR\nlatch", "#DCEBFA")
    ax.text(0.35, 3.15, "D", fontsize=12, color=NAVY, fontweight="bold")
    ax.text(0.35, 0.85, "EN", fontsize=12, color=NAVY, fontweight="bold")
    arrow(ax, 0.7, 3.15, 1.55, 2.3)
    arrow(ax, 3.1, 2.1, 3.65, 2.9)
    arrow(ax, 0.7, 0.9, 3.65, 0.95)
    ax.plot([0.95, 0.95, 3.65], [0.9, 2.55, 2.55], color=NAVY, lw=1.5)
    arrow(ax, 5.4, 2.95, 6.15, 2.4)
    arrow(ax, 5.4, 1.2, 6.15, 1.7)
    ax.text(8.45, 2.35, "Q", fontsize=12, color=GREEN, fontweight="bold")
    ax.text(8.45, 1.55, "Q'", fontsize=12, color=RED, fontweight="bold")
    ax.text(5, 0.22, "When EN = 0 the latch holds the last value of D.", ha="center", color=GOLD, fontsize=9)
    save(fig, "fig03_d_latch.png")


def fig_timing_latch():
    fig, ax = plt.subplots(figsize=(8.4, 3.8))
    t = np.linspace(0, 10, 1000)

    def pulse(tt, lo, hi):
        y = np.zeros_like(tt)
        y[(tt >= lo) & (tt < hi)] = 1
        return y

    en = pulse(t, 1.5, 4.0) + pulse(t, 6.2, 8.2)
    d = pulse(t, 0.8, 2.6) + pulse(t, 5.0, 7.2) + pulse(t, 8.6, 10)
    q = np.zeros_like(t)
    state = 0
    for i, ti in enumerate(t):
        if en[i] > 0.5:
            state = 1 if d[i] > 0.5 else 0
        q[i] = state

    for i, (sig, lab, col) in enumerate(((en, "EN", TEAL), (d, "D", NAVY), (q, "Q", GREEN))):
        y = sig * 0.7 + (2.4 - i * 1.05)
        ax.step(t, y, where="post", color=col, lw=2)
        ax.text(-0.15, 2.4 - i * 1.05 + 0.25, lab, ha="right", color=col, fontsize=11, fontweight="bold")
        ax.axhline(2.4 - i * 1.05, color="#DDD", lw=0.6)
    ax.set_xlim(-0.8, 10.3)
    ax.set_ylim(-0.2, 3.5)
    ax.axis("off")
    ax.set_title("D-latch timing: Q follows D only while EN is high", color=NAVY, fontsize=12)
    ax.axvspan(1.5, 4.0, color=TEAL, alpha=0.08)
    ax.axvspan(6.2, 8.2, color=TEAL, alpha=0.08)
    ax.text(2.7, 3.25, "transparent", ha="center", color=TEAL, fontsize=8)
    ax.text(7.2, 3.25, "transparent", ha="center", color=TEAL, fontsize=8)
    save(fig, "fig04_d_latch_timing.png")


def fig_master_slave():
    fig, ax = plt.subplots(figsize=(8.4, 3.5))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 4)
    ax.axis("off")
    ax.set_title("Master–slave D flip-flop (edge behaviour from two latches)", color=NAVY, fontsize=12)
    gate_box(ax, 1.6, 1.2, 2.4, 1.7, "Master\nD latch", "#DCEBFA")
    gate_box(ax, 5.5, 1.2, 2.4, 1.7, "Slave\nD latch", BOX2)
    ax.text(0.3, 2.35, "D", fontsize=12, color=NAVY, fontweight="bold")
    arrow(ax, 0.7, 2.3, 1.55, 2.3)
    arrow(ax, 4.05, 2.05, 5.45, 2.05)
    ax.text(8.15, 2.25, "Q", fontsize=12, color=GREEN, fontweight="bold")
    ax.plot([0.9, 0.9, 2.3], [0.55, 1.35, 1.35], color=NAVY, lw=1.4)
    ax.plot([0.9, 4.7, 4.7, 6.3], [0.55, 0.55, 1.35, 1.35], color=NAVY, lw=1.4)
    ax.text(0.2, 0.45, "CLK", fontsize=10, color=NAVY, fontweight="bold")
    ax.text(2.0, 0.72, "CLK", fontsize=8, color=NAVY)
    ax.text(5.0, 0.72, "CLK'", fontsize=8, color=NAVY)
    gate_box(ax, 3.85, 0.28, 0.7, 0.5, "NOT", "#F4E6D4")
    ax.text(5, 3.55, "Master loads while CLK = 1; slave updates when CLK falls.",
            ha="center", color=GOLD, fontsize=9)
    save(fig, "fig05_master_slave.png")


def fig_edge_timing():
    fig, ax = plt.subplots(figsize=(8.4, 3.7))
    t = np.linspace(0, 10, 1200)
    clk = ((t % 2.0) < 1.0).astype(float)
    d = np.zeros_like(t)
    d[(t >= 0.6) & (t < 3.3)] = 1
    d[(t >= 5.1) & (t < 7.6)] = 1
    q = np.zeros_like(t)
    state = 0
    prev = 0
    for i in range(len(t)):
        if clk[i] > 0.5 and prev < 0.5:  # rising edge
            state = d[i]
        q[i] = state
        prev = clk[i]
    for i, (sig, lab, col) in enumerate(((clk, "CLK", TEAL), (d, "D", NAVY), (q, "Q", GREEN))):
        y = sig * 0.7 + (2.4 - i * 1.05)
        ax.step(t, y, where="post", color=col, lw=2)
        ax.text(-0.2, 2.4 - i * 1.05 + 0.25, lab, ha="right", color=col, fontsize=11, fontweight="bold")
    for edge in range(1, 6):
        ax.axvline(edge * 2.0 - 2.0, color=RED, ls="--", lw=0.9, alpha=0.7)
    ax.text(0.05, 3.3, "sample", color=RED, fontsize=8)
    ax.set_xlim(-0.9, 10.3)
    ax.set_ylim(-0.2, 3.55)
    ax.axis("off")
    ax.set_title("Positive-edge D flip-flop: Q changes only at the rising clock edge", color=NAVY, fontsize=12)
    save(fig, "fig06_edge_timing.png")


def fig_jk():
    fig, ax = plt.subplots(figsize=(8.0, 3.6))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 4.2)
    ax.axis("off")
    ax.set_title("JK flip-flop symbol and the four useful actions", color=NAVY, fontsize=12)
    gate_box(ax, 3.3, 1.15, 2.6, 2.1, "JK\nflip-flop", "#DCEBFA")
    ax.text(1.3, 2.85, "J", fontsize=12, color=NAVY, fontweight="bold")
    ax.text(1.3, 1.55, "K", fontsize=12, color=NAVY, fontweight="bold")
    ax.text(1.05, 2.15, "CLK", fontsize=10, color=TEAL, fontweight="bold")
    arrow(ax, 1.6, 2.85, 3.25, 2.7)
    arrow(ax, 1.6, 1.55, 3.25, 1.55)
    arrow(ax, 1.7, 2.15, 3.25, 2.15)
    ax.text(6.2, 2.55, "Q", fontsize=12, color=GREEN, fontweight="bold")
    ax.text(6.2, 1.7, "Q'", fontsize=12, color=RED, fontweight="bold")
    ax.text(5, 0.35, "J K = 00 hold   |   01 reset   |   10 set   |   11 toggle",
            ha="center", color=GOLD, fontsize=10)
    save(fig, "fig07_jk_symbol.png")


def fig_t_ff():
    fig, ax = plt.subplots(figsize=(8.0, 3.4))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 4)
    ax.axis("off")
    ax.set_title("T flip-flop used as a divide-by-two counter bit", color=NAVY, fontsize=12)
    gate_box(ax, 3.4, 1.2, 2.4, 1.7, "T FF", BOX2)
    ax.text(1.3, 2.35, "T=1", fontsize=11, color=NAVY, fontweight="bold")
    ax.text(1.15, 1.55, "CLK", fontsize=10, color=TEAL, fontweight="bold")
    arrow(ax, 1.9, 2.3, 3.35, 2.3)
    arrow(ax, 1.7, 1.55, 3.35, 1.7)
    ax.text(6.05, 2.15, "Q", fontsize=12, color=GREEN, fontweight="bold")
    ax.annotate("", xy=(8.3, 2.0), xytext=(6.5, 2.0),
                arrowprops=dict(arrowstyle="-|>", color=NAVY, lw=1.5))
    ax.text(8.45, 2.0, "f/2", fontsize=11, color=NAVY, fontweight="bold")
    ax.text(5, 0.4, "If T is tied to 1, Q changes on every clock edge.", ha="center", color=GOLD, fontsize=9)
    save(fig, "fig08_t_ff.png")


def fig_setup_hold():
    fig, ax = plt.subplots(figsize=(8.4, 3.5))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 3.6)
    ax.axis("off")
    ax.set_title("Setup time and hold time around the active clock edge", color=NAVY, fontsize=12)
    ax.plot([1, 4.2, 4.2, 8.8], [1.15, 1.15, 2.35, 2.35], color=TEAL, lw=2.4)
    ax.plot([1.6, 3.1, 3.1, 6.6, 6.6, 9], [0.45, 0.45, 1.55, 1.55, 0.45, 0.45], color=NAVY, lw=2.2)
    ax.axvline(4.2, color=RED, ls="--", lw=1.2)
    ax.annotate("", xy=(3.1, 2.85), xytext=(4.2, 2.85),
                arrowprops=dict(arrowstyle="<->", color=GOLD, lw=1.4))
    ax.annotate("", xy=(4.2, 2.85), xytext=(5.15, 2.85),
                arrowprops=dict(arrowstyle="<->", color=GREEN, lw=1.4))
    ax.text(3.55, 3.1, "tsu", color=GOLD, ha="center", fontsize=10, fontweight="bold")
    ax.text(4.7, 3.1, "th", color=GREEN, ha="center", fontsize=10, fontweight="bold")
    ax.text(0.55, 2.25, "CLK", color=TEAL, fontsize=10, fontweight="bold")
    ax.text(0.7, 0.85, "D", color=NAVY, fontsize=10, fontweight="bold")
    ax.text(5, 0.12, "If D changes too late or too soon, the stored bit can be wrong (or metastable).",
            ha="center", color=GOLD, fontsize=8.5)
    save(fig, "fig09_setup_hold.png")


def fig_register():
    fig, ax = plt.subplots(figsize=(8.4, 3.6))
    ax.set_xlim(0, 10.2)
    ax.set_ylim(0, 4.2)
    ax.axis("off")
    ax.set_title("Four D flip-flops sharing one clock: a 4-bit register", color=NAVY, fontsize=12)
    for i, lab in enumerate(["D3", "D2", "D1", "D0"]):
        x = 1.1 + i * 2.15
        gate_box(ax, x, 1.35, 1.7, 1.45, "D FF\n" + lab[-1], "#DCEBFA")
        ax.text(x + 0.85, 3.15, lab, ha="center", color=NAVY, fontsize=10, fontweight="bold")
        arrow(ax, x + 0.85, 3.0, x + 0.85, 2.85)
        ax.text(x + 0.85, 0.85, "Q" + lab[-1], ha="center", color=GREEN, fontsize=10, fontweight="bold")
        arrow(ax, x + 0.85, 1.35, x + 0.85, 1.15)
    ax.plot([0.5, 9.5], [0.45, 0.45], color=TEAL, lw=1.8)
    for i in range(4):
        x = 1.1 + i * 2.15 + 0.85
        ax.plot([x, x], [0.45, 1.35], color=TEAL, lw=1.3)
    ax.text(0.35, 0.55, "CLK", color=TEAL, fontsize=10, fontweight="bold")
    save(fig, "fig10_register4.png")


def fig_shift():
    fig, ax = plt.subplots(figsize=(8.4, 3.3))
    ax.set_xlim(0, 10.2)
    ax.set_ylim(0, 3.6)
    ax.axis("off")
    ax.set_title("Serial-in / serial-out 4-bit shift register", color=NAVY, fontsize=12)
    ax.text(0.25, 2.05, "SIN", fontsize=10, color=NAVY, fontweight="bold")
    for i in range(4):
        x = 1.3 + i * 2.05
        gate_box(ax, x, 1.35, 1.55, 1.3, "FF" + str(3 - i), BOX2)
        if i < 3:
            arrow(ax, x + 1.55, 2.0, x + 2.05, 2.0)
    arrow(ax, 0.7, 2.0, 1.28, 2.0)
    ax.annotate("", xy=(9.55, 2.0), xytext=(8.55, 2.0),
                arrowprops=dict(arrowstyle="-|>", color=NAVY, lw=1.5))
    ax.text(9.65, 2.0, "SOUT", color=GREEN, fontsize=10, fontweight="bold")
    ax.plot([0.5, 9.3], [0.55, 0.55], color=TEAL, lw=1.6)
    ax.text(0.2, 0.65, "CLK", color=TEAL, fontsize=9, fontweight="bold")
    save(fig, "fig11_shift_reg.png")


def fig_sram_cell():
    fig, ax = plt.subplots(figsize=(8.0, 3.8))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 4.5)
    ax.axis("off")
    ax.set_title("Idea of one SRAM bit: a latch plus access transistors", color=NAVY, fontsize=12)
    gate_box(ax, 3.55, 1.45, 2.7, 1.7, "Cross-coupled\ninverters\n(1-bit latch)", "#DCEBFA")
    ax.text(0.7, 2.35, "BL", fontsize=11, color=NAVY, fontweight="bold")
    ax.text(8.6, 2.35, "BL'", fontsize=11, color=NAVY, fontweight="bold")
    ax.text(4.9, 3.85, "WL", ha="center", fontsize=11, color=TEAL, fontweight="bold")
    arrow(ax, 1.2, 2.3, 3.5, 2.3)
    arrow(ax, 8.4, 2.3, 6.3, 2.3)
    ax.plot([4.9, 4.9], [3.7, 3.2], color=TEAL, lw=1.6)
    ax.add_patch(Circle((2.55, 2.3), 0.16, fill=False, edgecolor=TEAL, lw=1.5))
    ax.add_patch(Circle((7.35, 2.3), 0.16, fill=False, edgecolor=TEAL, lw=1.5))
    ax.text(5, 0.4, "Word line = 1 connects the bit lines; Word line = 0 isolates the stored bit.",
            ha="center", color=GOLD, fontsize=9)
    save(fig, "fig12_sram_idea.png")


def fig_compare_bars():
    fig, ax = plt.subplots(figsize=(8.0, 3.6))
    labels = ["Holds a bit", "Needs clock", "Used in RAM cell", "Used in CPU\nregisters", "Easy lab build"]
    latch = [5, 1, 5, 2, 5]
    ff = [5, 5, 2, 5, 4]
    x = np.arange(len(labels))
    w = 0.35
    ax.bar(x - w / 2, latch, w, label="Latch", color=TEAL)
    ax.bar(x + w / 2, ff, w, label="Flip-flop", color=NAVY)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=8)
    ax.set_ylim(0, 6.2)
    ax.set_ylabel("How common in this course (1–5)", fontsize=9, color=GOLD)
    ax.set_title("Where I would pick a latch versus a flip-flop", color=NAVY, fontsize=12)
    ax.legend(frameon=False)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    save(fig, "fig13_compare_bars.png")


def fig_types_map():
    fig, ax = plt.subplots(figsize=(8.2, 3.8))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 4.4)
    ax.axis("off")
    ax.set_title("Family tree used in first-year digital systems", color=NAVY, fontsize=12)
    gate_box(ax, 3.5, 3.15, 3.0, 0.85, "Sequential bit cell", "#DCEBFA")
    gate_box(ax, 0.7, 1.7, 2.6, 0.85, "Latches", BOX)
    gate_box(ax, 6.6, 1.7, 2.6, 0.85, "Flip-flops", BOX2)
    gate_box(ax, 0.25, 0.35, 1.5, 0.7, "SR", "#F8D7DA")
    gate_box(ax, 1.95, 0.35, 1.5, 0.7, "D", "#E3F2E6")
    gate_box(ax, 5.7, 0.35, 1.35, 0.7, "D", "#E3F2E6")
    gate_box(ax, 7.15, 0.35, 1.35, 0.7, "JK", "#DCEBFA")
    gate_box(ax, 8.55, 0.35, 1.2, 0.7, "T", BOX2)
    arrow(ax, 4.2, 3.15, 2.0, 2.55)
    arrow(ax, 5.8, 3.15, 7.9, 2.55)
    save(fig, "fig14_family_tree.png")


def fig_lab_breadboard():
    fig, ax = plt.subplots(figsize=(8.0, 3.2))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 3.5)
    ax.axis("off")
    ax.set_title("Typical first-year lab chain (what we actually connect)", color=NAVY, fontsize=12)
    steps = [("DIP switch\n/ button", BOX), ("74xx latch\nor FF IC", "#DCEBFA"),
             ("LED +\nresistor", "#E3F2E6"), ("Logic probe\nor LED Q", BOX2)]
    for i, (t, c) in enumerate(steps):
        gate_box(ax, 0.45 + i * 2.45, 1.05, 2.05, 1.45, t, c)
        if i < 3:
            arrow(ax, 2.5 + i * 2.45, 1.75, 2.85 + i * 2.45, 1.75)
    ax.text(5, 0.4, "Clock often comes from a 555 timer or a push-button with debounce.",
            ha="center", color=GOLD, fontsize=9)
    save(fig, "fig15_lab_chain.png")


if __name__ == "__main__":
    fig_memory_ladder()
    fig_sr_latch()
    fig_d_latch()
    fig_timing_latch()
    fig_master_slave()
    fig_edge_timing()
    fig_jk()
    fig_t_ff()
    fig_setup_hold()
    fig_register()
    fig_shift()
    fig_sram_cell()
    fig_compare_bars()
    fig_types_map()
    fig_lab_breadboard()
    print("done")
