#!/usr/bin/env python
"""Pipeline completo: EDA + testes de Benford por região x setor.

Exemplos
--------
    python scripts/run_analysis.py --demo
    python scripts/run_analysis.py --input data/raw/BASE_DE_DADOS_DESEMBOLSO_2020.xlsx
    python scripts/run_analysis.py --input data/raw/base.xlsx --round-base 1000
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # backend sem janela (funciona em servidores/CI)

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from benford_bndes import data, eda, plots  # noqa: E402
from benford_bndes.benford import DIGIT_TESTS, analyze_all  # noqa: E402
from benford_bndes.synthetic import make_demo_dataframe  # noqa: E402


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--input", type=Path, help="Arquivo .xlsx/.csv com os desembolsos.")
    p.add_argument("--demo", action="store_true", help="Usa dados sintéticos em vez de um arquivo.")
    p.add_argument("--output", type=Path, default=ROOT / "outputs", help="Pasta de saída.")
    p.add_argument("--min-value", type=float, default=1000, help="Valor mínimo analisado (padrão: 1000).")
    p.add_argument("--min-n", type=int, default=100, help="Ignora subconjuntos com menos observações.")
    p.add_argument(
        "--group-by",
        nargs="+",
        default=["REGIÃO", "SETOR BNDES"],
        help="Colunas que definem os subconjuntos (padrão: REGIÃO e SETOR BNDES).",
    )
    p.add_argument(
        "--round-base",
        type=float,
        default=None,
        help="Se informado, roda também uma variante sem valores múltiplos desta base (ex.: 1000).",
    )
    p.add_argument("--no-eda", action="store_true", help="Pula a análise exploratória.")
    p.add_argument("--no-subset-plots", action="store_true", help="Não gera um gráfico por subconjunto.")
    p.add_argument("--seed", type=int, default=42, help="Semente dos dados sintéticos (--demo).")
    return p.parse_args()


def run_eda(df: pd.DataFrame, out_dir: Path) -> None:
    eda_dir = out_dir / "eda"
    eda_dir.mkdir(parents=True, exist_ok=True)
    values = df[data.VALUE_COL]

    eda.describe_values(values).to_csv(eda_dir / "estatisticas_descritivas.csv")
    eda.cardinality(df, exclude=[data.VALUE_COL]).to_csv(eda_dir / "cardinalidade.csv")
    eda.top_repeated_values(values).to_csv(eda_dir / "valores_mais_repetidos.csv", index=False)
    eda.round_value_share(values).to_csv(eda_dir / "participacao_valores_redondos.csv", index=False)

    eda.plot_value_distribution(df, path=eda_dir / "distribuicao_log10.png")
    if "REGIÃO" in df.columns:
        eda.plot_violin_by_group(df, "REGIÃO", path=eda_dir / "violin_regiao.png")
    eda.run_categorical_plots(df, eda_dir)

    print("\n== Valores mais repetidos ==")
    print(eda.top_repeated_values(values, 8).to_string(index=False))
    print("\n== Participação de valores redondos ==")
    print(eda.round_value_share(values).to_string(index=False))


def run_variant(df, variant, group_cols, out_dir, min_n, plot_subsets):
    """Roda os 3 testes em todos os subconjuntos de uma variante da base."""
    summaries, digit_tables = [], []

    for label, keys, sub in data.iter_subsets(df, group_cols):
        n = len(sub)
        if n < min_n:
            print(f"[{variant}] ignorando '{label}': apenas {n} observações (< {min_n}).")
            continue

        results = analyze_all(sub[data.VALUE_COL])
        for test, res in results.items():
            summaries.append({"variante": variant, "subconjunto": label, **keys, **res.summary})
            digit_tables.append(
                res.table.reset_index().assign(variante=variant, subconjunto=label, teste=test)
            )

        if plot_subsets:
            path = out_dir / "figures" / "benford" / variant / f"{data.slugify(label)}.png"
            plots.plot_benford_panel(results, f"{label}  [{variant}]", path)

    summary = pd.DataFrame(summaries)
    if not summary.empty:
        # Correção de Bonferroni: dezenas de testes simultâneos geram falsos positivos por acaso.
        summary["p_valor_bonferroni"] = (summary["p_valor"] * len(summary)).clip(upper=1.0)
        summary["rejeita_h0_bonferroni"] = summary["p_valor_bonferroni"] < 0.05

        if len(group_cols) == 2:
            for test in DIGIT_TESTS:
                sel = summary[(summary["teste"] == test) & (summary[group_cols[0]] != "TODOS")]
                if sel.empty:
                    continue
                pivot = sel.pivot(index=group_cols[0], columns=group_cols[1], values="mad")
                plots.plot_heatmap(
                    pivot,
                    f"MAD — {DIGIT_TESTS[test].label} [{variant}]",
                    out_dir / "figures" / f"heatmap_mad_{test}_{variant}.png",
                )
    return summary, (pd.concat(digit_tables, ignore_index=True) if digit_tables else pd.DataFrame())


def main() -> None:
    args = parse_args()
    if args.demo:
        df = make_demo_dataframe(seed=args.seed)
        print("Usando dados sintéticos (--demo).")
    elif args.input:
        df = data.load_disbursements(args.input)
    else:
        sys.exit(f"Informe --input ou --demo.\n{data.DOWNLOAD_HINT}")

    out_dir: Path = args.output
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"Base carregada: {df.shape[0]:,} linhas x {df.shape[1]} colunas".replace(",", "."))
    print(f"Valores ausentes na coluna de desembolsos: {int(df[data.VALUE_COL].isna().sum())}")

    if not args.no_eda:
        run_eda(df, out_dir)

    missing = [c for c in args.group_by if c not in df.columns]
    if missing:
        sys.exit(f"Colunas de agrupamento inexistentes: {missing}")

    base = data.filter_values(df, args.min_value)
    print(f"\nObservações com valor >= {args.min_value:,.0f}: {len(base):,}".replace(",", "."))

    variants = {"completo": base}
    if args.round_base:
        variants[f"sem_redondos_{int(args.round_base)}"] = data.remove_round_values(base, args.round_base)

    all_summaries, all_tables = [], []
    for name, frame in variants.items():
        summary, tables = run_variant(
            frame, name, args.group_by, out_dir, args.min_n, not args.no_subset_plots
        )
        all_summaries.append(summary)
        all_tables.append(tables)

    summary = pd.concat(all_summaries, ignore_index=True)
    tables = pd.concat(all_tables, ignore_index=True)
    summary.to_csv(out_dir / "resumo_benford.csv", index=False)
    tables.to_csv(out_dir / "tabelas_digitos.csv", index=False)

    cols = ["variante", "subconjunto", "teste", "n", "chi2", "p_valor", "mad", "conformidade"]
    print("\n== Resumo dos testes ==")
    print(summary[cols].to_string(index=False, float_format=lambda v: f"{v:.4g}"))
    print(f"\nResultados salvos em: {out_dir}")


if __name__ == "__main__":
    main()
