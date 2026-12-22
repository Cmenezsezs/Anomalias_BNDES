"""Gráficos da análise de Benford."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

from .benford import DIGIT_TESTS, Z_CRITICAL_5PCT, BenfordResult

COLOR_OK = "#4c78a8"
COLOR_FLAG = "#d62728"


def plot_benford(result: BenfordResult, ax=None, title: str | None = None):
    """Barras = observado (vermelho quando |z| > 1,96); linha = esperado por Benford."""
    table = result.table
    s = result.summary
    if ax is None:
        _, ax = plt.subplots(figsize=(10, 4))

    x = np.arange(len(table))
    colors = np.where(table["z"] > Z_CRITICAL_5PCT, COLOR_FLAG, COLOR_OK)
    ax.bar(x, table["pct_observado"] * 100, color=colors, width=0.8)
    ax.plot(x, table["pct_esperado"] * 100, color="black", marker="o", ms=3, lw=1.2)

    many = len(table) > 10
    ax.set_xticks(x)
    ax.set_xticklabels(table.index, rotation=90 if many else 0, fontsize=7 if many else 10)
    ax.set_ylabel("% das observações")
    ax.set_xlabel(DIGIT_TESTS[result.test].label)
    ax.set_title(
        title
        or f"{s['descricao']}  |  n={s['n']:,}  MAD={s['mad']:.4f} ({s['conformidade']})  "
        f"χ²={s['chi2']:.1f} (p={s['p_valor']:.3g})".replace(",", "."),
        fontsize=10,
    )
    ax.legend(
        handles=[
            Patch(color=COLOR_OK, label="Observado (|z| ≤ 1,96)"),
            Patch(color=COLOR_FLAG, label="Observado (|z| > 1,96)"),
            Line2D([0], [0], color="black", marker="o", ms=4, label="Esperado (Benford)"),
        ],
        loc="upper right",
        fontsize=8,
    )
    ax.grid(axis="y", alpha=0.3)
    return ax


def plot_benford_panel(results: dict[str, BenfordResult], title: str, path: str | Path | None = None):
    """Painel com os três testes empilhados."""
    fig, axes = plt.subplots(3, 1, figsize=(14, 13), gridspec_kw={"height_ratios": [1, 1, 1.2]})
    for ax, test in zip(axes, DIGIT_TESTS):
        plot_benford(results[test], ax=ax)
    fig.suptitle(title, fontsize=13, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    if path is not None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(path, dpi=130, bbox_inches="tight")
        plt.close(fig)
    return fig


def plot_heatmap(pivot: pd.DataFrame, title: str, path: str | Path | None = None, fmt: str = ".4f"):
    """Mapa de calor (ex.: MAD por região x setor)."""
    fig, ax = plt.subplots(figsize=(1.8 * max(pivot.shape[1], 3) + 2, 0.7 * max(pivot.shape[0], 3) + 2))
    sns.heatmap(pivot, annot=True, fmt=fmt, cmap="YlOrRd", cbar_kws={"label": "MAD"}, ax=ax)
    ax.set_title(title)
    ax.set_xlabel("")
    ax.set_ylabel("")
    fig.tight_layout()
    if path is not None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(path, dpi=130, bbox_inches="tight")
        plt.close(fig)
    return fig
