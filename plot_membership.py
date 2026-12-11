"""Рисует графики функций принадлежности всех нечётких переменных в docs/plots.

Запуск: python plot_membership.py
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from app.fuzzy.variables import (COMPLEXITY, CONFIDENCE_TERMS, EXPERIENCE,
                                 SHARE_TERMS, TIME, FuzzyVariable)

OUT = Path(__file__).parent / "docs" / "plots"
COLORS = ["#2a78b8", "#d4702a", "#3a9a4a", "#7a4fb0"]


def plot(var: FuzzyVariable, filename: str, xlabel: str):
    lo, hi = var.universe
    xs = np.linspace(lo, hi, 961)
    fig, ax = plt.subplots(figsize=(8, 3.2))
    for (term, _), color in zip(var.terms.items(), COLORS):
        ys = [var.fuzzify(x)[term] for x in xs]
        ax.plot(xs, ys, label=term, color=color, linewidth=2.2)
        ax.fill_between(xs, ys, alpha=0.08, color=color)
    ax.set_title(var.label)
    ax.set_xlabel(xlabel)
    ax.set_ylabel("степень принадлежности")
    ax.set_ylim(-0.03, 1.08)
    ax.set_xlim(lo, hi)
    ax.grid(alpha=0.25)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.28), ncol=len(var.terms), frameon=False)
    fig.tight_layout()
    fig.savefig(OUT / filename, dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    plot(TIME, "time.png", "часы")
    plot(EXPERIENCE, "experience.png", "опыт, 0–100")
    plot(FuzzyVariable("share", "Доля способа в истории (голос, текст, фото, озвучка, картинка)",
                       (0, 100), SHARE_TERMS), "share.png", "доля, %")
    plot(FuzzyVariable("conf", "Уверенность распознавания", (0, 1), CONFIDENCE_TERMS),
         "confidence.png", "уверенность, 0–1")
    plot(COMPLEXITY, "complexity.png", "сложность, 0–10")
    print("Графики сохранены в", OUT)
