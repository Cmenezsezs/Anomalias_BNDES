"""Geradores de dados sintéticos para validar o pipeline."""

from __future__ import annotations

import numpy as np
import pandas as pd

VALUE_COL = "DESEMBOLSOS (R$)"


def benford_sample(n: int, low_exp: float = 3, high_exp: float = 8, seed: int | None = None) -> np.ndarray:
    """Amostra log-uniforme: segue a Lei de Benford quando o intervalo cobre ordens de grandeza inteiras."""
    rng = np.random.default_rng(seed)
    return 10 ** rng.uniform(low_exp, high_exp, n)


def uniform_sample(n: int, high: int = 100_000, seed: int | None = None) -> np.ndarray:
    """Amostra uniforme em [1, high]: NÃO segue Benford (contraexemplo)."""
    rng = np.random.default_rng(seed)
    return rng.integers(1, high + 1, n).astype(float)


def make_demo_dataframe(n_per_group: int = 1500, seed: int = 42) -> pd.DataFrame:
    """DataFrame sintético com o mesmo formato das colunas usadas na análise.

    Dois subconjuntos recebem anomalias propositais para demonstrar a detecção:
    * NORDESTE / AGROPECUÁRIA: 35% dos valores trocados por valores redondos;
    * NORTE / INFRAESTRUTURA: valores uniformes (não-Benford).
    """
    rng = np.random.default_rng(seed)
    regions = ["NORTE", "NORDESTE", "CENTRO OESTE", "SUDESTE", "SUL"]
    sectors = ["AGROPECUÁRIA", "COMÉRCIO E SERVIÇOS", "INDUSTRIA", "INFRAESTRUTURA"]

    frames = []
    for region in regions:
        for sector in sectors:
            values = benford_sample(n_per_group, seed=int(rng.integers(0, 2**31 - 1)))
            if (region, sector) == ("NORDESTE", "AGROPECUÁRIA"):
                mask = rng.random(n_per_group) < 0.35
                values[mask] = rng.choice([50_000, 100_000, 200_000], mask.sum())
            elif (region, sector) == ("NORTE", "INFRAESTRUTURA"):
                values = rng.uniform(1_000, 100_000, n_per_group)
            frames.append(
                pd.DataFrame({"REGIÃO": region, "SETOR BNDES": sector, VALUE_COL: np.round(values, 2)})
            )
    return pd.concat(frames, ignore_index=True)
