"""Análise exploratória dos desembolsos."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib.ticker import FuncFormatter

from .data import VALUE_COL, is_multiple_of, slugify


# ---------------------------------------------------------------- formatação
def _br_number(x: float, decimals: int = 2) -> str:
    return f"{x:,.{decimals}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def format_brl(value: float) -> str:
    """Formata valores em reais: R$ 1,23 Mi / Bi / Tri."""
    for limit, suffix in ((1e12, "Tri"), (1e9, "Bi"), (1e6, "Mi")):
        if abs(value) >= limit:
            return f"R$ {_br_number(value / limit)} {suffix}"
    return f"R$ {_br_number(value)}"


# ------------------------------------------------------------------ tabelas
def describe_values(series: pd.Series) -> pd.DataFrame:
    """Estatísticas descritivas (tendência central, dispersão e forma)."""
    s = series.dropna().astype(float)
    return pd.DataFrame(
        {
            "n": [len(s)],
            "min": [s.min()],
            "max": [s.max()],
            "amplitude": [s.max() - s.min()],
            "media": [s.mean()],
            "mediana": [s.median()],
            "desvio_padrao": [s.std(ddof=0)],
            "assimetria": [s.skew()],
            "curtose": [s.kurtosis()],
        },
        index=[series.name or "valor"],
    )


def cardinality(df: pd.DataFrame, exclude: list[str] | None = None) -> pd.DataFrame:
    """Número de valores distintos por coluna (códigos numéricos tratados como categorias)."""
    cols = [c for c in df.columns if c not in (exclude or [])]
    return df[cols].nunique().rename("valores_distintos").to_frame()


def top_repeated_values(series: pd.Series, n: int = 15) -> pd.DataFrame:
    """Valores mais repetidos — útil para identificar valores redondos/padronizados."""
    counts = series.value_counts().head(n)
    return pd.DataFrame(
        {
            "valor": counts.index,
            "ocorrencias": counts.values,
            "pct_das_linhas": counts.values / len(series) * 100,
        }
    )


def round_value_share(series: pd.Series, bases=(100, 1_000, 10_000, 100_000)) -> pd.DataFrame:
    """Percentual de valores que são múltiplos de cada base."""
    return pd.DataFrame(
        {
            "multiplo_de": list(bases),
            "pct_das_linhas": [float(is_multiple_of(series, b).mean() * 100) for b in bases],
        }
    )


# ----------------------------------------------------------------- gráficos
def _save(fig, path: str | Path | None):
    if path is not None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(path, dpi=130, bbox_inches="tight")
        plt.close(fig)
    return fig


def plot_value_distribution(df: pd.DataFrame, value_col: str = VALUE_COL, path=None):
    """Histograma em escala log10 (a distribuição bruta é extremamente assimétrica)."""
    values = df.loc[df[value_col] > 0, value_col]
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.hist(np.log10(values), bins=60, color="#4c78a8")
    ax.set_xlabel("log10(desembolso em R$)")
    ax.set_ylabel("Número de desembolsos")
    ax.set_title("Distribuição dos desembolsos (escala logarítmica)")
    ax.grid(alpha=0.3)
    return _save(fig, path)


def plot_violin_by_group(df: pd.DataFrame, group_col: str, value_col: str = VALUE_COL, path=None):
    """Violin plot de log10(desembolso) por grupo — substitui o corte arbitrário '< 100000'."""
    tmp = df.loc[df[value_col] > 0, [group_col, value_col]].copy()
    tmp["log10_valor"] = np.log10(tmp[value_col])
    fig, ax = plt.subplots(figsize=(10, 5))
    sns.violinplot(data=tmp, x=group_col, y="log10_valor", cut=0, inner="quartile", ax=ax)
    ax.set_ylabel("log10(desembolso em R$)")
    ax.set_title(f"Desembolsos por {group_col}")
    ax.grid(axis="y", alpha=0.3)
    return _save(fig, path)


def plot_totals_by_category(
    df: pd.DataFrame, column: str, value_col: str = VALUE_COL, top_n: int = 15, path=None
):
    """Valor total e número de desembolsos por categoria (top N)."""
    grouped = df.groupby(column)[value_col].agg(total="sum", quantidade="count")
    top_total = grouped["total"].nlargest(top_n).sort_values()
    top_count = grouped["quantidade"].nlargest(top_n).sort_values()

    fig, axes = plt.subplots(1, 2, figsize=(16, max(3.5, 0.35 * len(top_total) + 1.5)))
    axes[0].barh(top_total.index.astype(str), top_total.values, color="#4c78a8")
    axes[0].xaxis.set_major_formatter(FuncFormatter(lambda v, _: format_brl(v)))
    axes[0].set_title("Valor total desembolsado")
    axes[1].barh(top_count.index.astype(str), top_count.values, color="#f58518")
    axes[1].set_title("Número de desembolsos")
    for ax in axes:
        ax.grid(axis="x", alpha=0.3)
    suffix = f" (top {top_n} de {len(grouped)})" if len(grouped) > top_n else ""
    fig.suptitle(f"{column}{suffix}", fontweight="bold")
    fig.tight_layout()
    return _save(fig, path)


def run_categorical_plots(df: pd.DataFrame, out_dir: str | Path, value_col: str = VALUE_COL, top_n: int = 15):
    """Gera os gráficos por categoria para todas as colunas de texto com mais de 1 valor."""
    out_dir = Path(out_dir)
    for col in df.select_dtypes(include=["object", "string"]).columns:
        if col == value_col or df[col].nunique() < 2:
            continue
        plot_totals_by_category(df, col, value_col, top_n, out_dir / f"categoria_{slugify(col)}.png")
