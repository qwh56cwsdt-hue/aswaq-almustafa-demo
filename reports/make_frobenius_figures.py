"""Educational figures for the Method of Frobenius report."""
from pathlib import Path

import math

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import numpy as np

OUT = Path(__file__).resolve().parent / "figures"
OUT.mkdir(parents=True, exist_ok=True)

NAVY = "#003366"
TEAL = "#00464B"
BROWN = "#5C3317"
GOLD = "#C4A35A"
CREAM = "#F7F1E3"
BOX = "#E8F0F7"
BOX2 = "#EAF4F2"
BOX3 = "#F6EDE4"


def save(fig, name):
    fig.savefig(OUT / name, dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def fig_classification():
    fig, ax = plt.subplots(figsize=(8.4, 4.6))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 6)
    ax.axis("off")
    ax.set_title("Classification of a point x0 for y'' + P y' + Q y = 0",
                 color=NAVY, fontsize=12, pad=8, fontweight="bold")

    def box(x, y, w, h, text, fc, ec=NAVY):
        p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.12,rounding_size=0.15",
                           facecolor=fc, edgecolor=ec, linewidth=1.4)
        ax.add_patch(p)
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center",
                fontsize=8.4, color=BROWN, wrap=True)

    box(3.1, 4.7, 3.8, 0.95, "Start with standard form\ny'' + P(x) y' + Q(x) y = 0", BOX)
    box(3.1, 3.15, 3.8, 0.95, "Are P and Q analytic at x0?", BOX2)
    box(0.25, 1.15, 2.9, 1.15, "Ordinary point\nordinary power series\nworks", "#D9E8D3", "#2F6B3A")
    box(3.55, 1.15, 2.9, 1.15, "Regular singular\n(x-x0)P and (x-x0)^2 Q\nanalytic  →  Frobenius", BOX, NAVY)
    box(6.85, 1.15, 2.9, 1.15, "Irregular singular\nFrobenius may fail\nneed other methods", "#F3D6D6", "#8B1E1E")

    for x1, y1, x2, y2 in [(5.0, 4.7, 5.0, 4.1), (5.0, 3.15, 1.7, 2.3),
                           (5.0, 3.15, 5.0, 2.3), (5.0, 3.15, 8.3, 2.3)]:
        ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>",
                                     mutation_scale=12, color=TEAL, lw=1.2))
    ax.text(2.55, 2.72, "yes", color=TEAL, fontsize=8)
    ax.text(6.55, 2.72, "no, but milder", color=TEAL, fontsize=8)
    ax.text(8.55, 2.72, "worse", color="#8B1E1E", fontsize=8)
    save(fig, "fig01_point_classification.png")


def fig_series():
    fig, ax = plt.subplots(figsize=(8.4, 3.5))
    ax.axis("off")
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 4)
    ax.set_title("The Frobenius ansatz about x = 0", color=NAVY, fontsize=12, fontweight="bold")
    ax.text(5, 2.55, r"$y = x^{r}\sum_{n=0}^{\infty} a_n x^{n},\qquad a_0\neq 0$",
            ha="center", va="center", fontsize=16, color=TEAL)
    ax.text(1.6, 1.15, "leading power\nchosen by the\nindicial equation", ha="center",
            fontsize=8.5, color=BROWN,
            bbox=dict(boxstyle="round", fc=CREAM, ec=GOLD))
    ax.text(5.0, 1.15, "analytic series\ncoefficients from\na recurrence", ha="center",
            fontsize=8.5, color=BROWN,
            bbox=dict(boxstyle="round", fc=BOX, ec=NAVY))
    ax.text(8.4, 1.15, "a0 is free\n(normalisation)", ha="center",
            fontsize=8.5, color=BROWN,
            bbox=dict(boxstyle="round", fc=BOX2, ec=TEAL))
    save(fig, "fig02_frobenius_ansatz.png")


def fig_cases():
    fig, ax = plt.subplots(figsize=(8.6, 4.2))
    ax.axis("off")
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 6)
    ax.set_title("The three indicial-root cases (r1 ≥ r2)", color=NAVY,
                 fontsize=12, fontweight="bold")
    items = [
        (0.3, "Case I", "r1 − r2 not an integer",
         "Two independent\nFrobenius series\ny1, y2 = x^{ri} Σ an x^n", "#D9E8D3", "#2F6B3A"),
        (4.15, "Case II", "r1 = r2  (repeated root)",
         "One series y1\nplus a logarithm:\ny2 = y1 ln x + series", BOX, NAVY),
        (8.0, "Case III", "r1 − r2 = N = 1, 2, 3, …",
         "y1 always exists.\ny2 may be a series\nor may need ln x", "#F6EDE4", BROWN),
    ]
    for x, title, cond, body, fc, ec in items:
        p = FancyBboxPatch((x, 0.55), 3.7, 4.6, boxstyle="round,pad=0.15,rounding_size=0.18",
                           facecolor=fc, edgecolor=ec, linewidth=1.6)
        ax.add_patch(p)
        ax.text(x + 1.85, 4.55, title, ha="center", fontsize=12, color=ec, fontweight="bold")
        ax.text(x + 1.85, 3.85, cond, ha="center", fontsize=8.6, color=BROWN, style="italic")
        ax.text(x + 1.85, 2.15, body, ha="center", fontsize=8.7, color=BROWN)
    save(fig, "fig03_three_cases.png")


def fig_bessel():
    # J0, J1 via the standard power series (enough terms for a clean plot)
    x = np.linspace(0, 12, 500)

    def jn(nu, x):
        s = np.zeros_like(x, dtype=float)
        term = (x / 2.0) ** nu / math.gamma(nu + 1)
        s += term
        for k in range(1, 40):
            term = term * (-1.0) * (x / 2.0) ** 2 / (k * (k + nu))
            s += term
        return s

    fig, ax = plt.subplots(figsize=(8.4, 3.8))
    ax.plot(x, jn(0, x), color=NAVY, lw=2.0, label=r"$J_0(x)$")
    ax.plot(x, jn(1, x), color=TEAL, lw=2.0, label=r"$J_1(x)$")
    ax.axhline(0, color="#888", lw=0.7)
    ax.set_xlim(0, 12)
    ax.set_ylim(-0.5, 1.15)
    ax.set_xlabel("x", color=BROWN)
    ax.set_ylabel("Jν(x)", color=BROWN)
    ax.set_title("Bessel functions of the first kind (Frobenius series at x = 0)",
                 color=NAVY, fontsize=11, fontweight="bold")
    ax.legend(frameon=False)
    ax.grid(True, alpha=0.25)
    for spine in ax.spines.values():
        spine.set_color("#888")
    save(fig, "fig04_bessel_j0_j1.png")


def fig_euler():
    fig, ax = plt.subplots(figsize=(8.4, 3.6))
    ax.axis("off")
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 5)
    ax.set_title("Euler equation as the model for Frobenius cases",
                 color=NAVY, fontsize=12, fontweight="bold")
    ax.text(5, 4.35, r"$x^2 y'' + A x y' + B y = 0$   →   try   $y = x^r$",
            ha="center", fontsize=13, color=TEAL)
    rows = [
        (1.6, "Distinct roots", r"$y = A x^{r_1} + B x^{r_2}$"),
        (5.0, "Equal roots", r"$y = (A + B\ln x)\, x^{r}$"),
        (8.4, "Same idea later", "Frobenius adds an\nanalytic series factor"),
    ]
    for x, t, b in rows:
        p = FancyBboxPatch((x - 1.55, 0.7), 3.1, 2.6, boxstyle="round,pad=0.12,rounding_size=0.15",
                           facecolor=CREAM, edgecolor=NAVY, linewidth=1.3)
        ax.add_patch(p)
        ax.text(x, 2.7, t, ha="center", fontsize=10, color=NAVY, fontweight="bold")
        ax.text(x, 1.7, b, ha="center", fontsize=9, color=BROWN)
    save(fig, "fig05_euler_model.png")


def fig_roadmap():
    fig, ax = plt.subplots(figsize=(8.4, 4.8))
    ax.axis("off")
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 8)
    ax.set_title("Exam roadmap for a Frobenius question", color=NAVY,
                 fontsize=12, fontweight="bold")
    steps = [
        "1. Write the ODE in standard form and test x0.",
        "2. If regular singular, assume y = x^r Σ an x^n, a0 ≠ 0.",
        "3. Differentiate, substitute, and align powers of x.",
        "4. Lowest power → indicial equation → roots r1, r2.",
        "5. Identify Case I / II / III from r1 − r2.",
        "6. Use the recurrence for the larger root first.",
        "7. Write y1 (and y2 if it exists) with the first terms.",
        "8. If a second series fails, state the logarithmic form.",
    ]
    for i, s in enumerate(steps):
        y = 7.1 - i * 0.82
        p = FancyBboxPatch((0.45, y - 0.28), 9.1, 0.68, boxstyle="round,pad=0.08,rounding_size=0.12",
                           facecolor=BOX if i % 2 == 0 else CREAM, edgecolor=NAVY, linewidth=1.0)
        ax.add_patch(p)
        ax.text(0.7, y + 0.05, s, va="center", fontsize=9.2, color=BROWN)
    save(fig, "fig06_exam_roadmap.png")


def fig_example1():
    fig, ax = plt.subplots(figsize=(8.4, 3.6))
    n = np.arange(0, 6)
    # coefficients for Example 1 with a0 = 1
    # r = 1/2: a0=1, a1=1/3, a2=1/30, a3=1/630, a4=1/22680, a5=1/1247400
    c_half = [1, 1 / 3, 1 / 30, 1 / 630, 1 / 22680, 1 / 1247400]
    # r = 0: a0=1, a1=1, a2=1/6, a3=1/90, a4=1/2520, a5=1/113400
    c_zero = [1, 1, 1 / 6, 1 / 90, 1 / 2520, 1 / 113400]
    w = 0.35
    ax.bar(n - w / 2, np.log10(np.array(c_half)), width=w, color=NAVY, label=r"$r = 1/2$")
    ax.bar(n + w / 2, np.log10(np.array(c_zero)), width=w, color=TEAL, label=r"$r = 0$")
    ax.set_xticks(n)
    ax.set_xlabel("coefficient index n", color=BROWN)
    ax.set_ylabel(r"$\log_{10} |a_n|$  (a0 = 1)", color=BROWN)
    ax.set_title("Example 1: decay of Frobenius coefficients", color=NAVY,
                 fontsize=11, fontweight="bold")
    ax.legend(frameon=False)
    ax.grid(True, axis="y", alpha=0.25)
    save(fig, "fig07_example1_coeffs.png")


def fig_radius():
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    ax.set_aspect("equal")
    circ = plt.Circle((0, 0), 2.2, fill=False, color=NAVY, lw=2)
    ax.add_patch(circ)
    ax.plot(0, 0, "o", color=TEAL, ms=8)
    ax.plot(2.2, 0, "s", color="#8B1E1E", ms=8)
    ax.annotate("expansion\ncentre x0", xy=(0, 0), xytext=(-1.7, 1.15),
                fontsize=8, color=BROWN, arrowprops=dict(arrowstyle="->", color=TEAL))
    ax.annotate("nearest\nsingularity", xy=(2.2, 0), xytext=(2.45, 1.15),
                fontsize=8, color=BROWN, arrowprops=dict(arrowstyle="->", color="#8B1E1E"))
    ax.annotate("", xy=(2.2, -0.15), xytext=(0, -0.15),
                arrowprops=dict(arrowstyle="<->", color=GOLD, lw=1.6))
    ax.text(1.1, -0.55, "radius R", ha="center", color=NAVY, fontsize=9)
    ax.set_xlim(-3.1, 3.6)
    ax.set_ylim(-2.6, 2.6)
    ax.axis("off")
    ax.set_title("Radius of convergence is limited by the nearest singularity",
                 color=NAVY, fontsize=11, fontweight="bold")
    save(fig, "fig08_radius.png")


if __name__ == "__main__":
    fig_classification()
    fig_series()
    fig_cases()
    fig_bessel()
    fig_euler()
    fig_roadmap()
    fig_example1()
    fig_radius()
    print("wrote", sorted(p.name for p in OUT.glob("*.png")))
