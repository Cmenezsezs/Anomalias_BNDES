"""Núcleo estatístico da Lei de Benford.

Implementa três testes de dígitos (primeiro, segundo e dois primeiros dígitos) e
as estatísticas usadas para avaliar a aderência dos dados à distribuição esperada:

* qui-quadrado (com valor-p);
* MAD (Mean Absolute Deviation) com as faixas de conformidade de Nigrini (2012);
* estatística Z por dígito (com correção de continuidade).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats


@dataclass(frozen=True)
class DigitTest:
    """Configuração de um teste de dígitos."""

    key: str
    label: str
    # Limites superiores de MAD para: conformidade próxima, aceitável, marginal.
    mad_limits: tuple[float, float, float]


DIGIT_TESTS: dict[str, DigitTest] = {
    "first": DigitTest("first", "Primeiro dígito", (0.006, 0.012, 0.015)),
    "second": DigitTest("second", "Segundo dígito", (0.008, 0.010, 0.012)),
    "first_two": DigitTest("first_two", "Dois primeiros dígitos", (0.0012, 0.0018, 0.0022)),
}

CONFORMITY_LABELS = (
    "Conformidade próxima",
    "Conformidade aceitável",
    "Conformidade marginal",
    "Não conformidade",
)

Z_CRITICAL_5PCT = 1.96
# Regra prática (não é um limite rígido): amostras menores tornam os testes de
# 2º dígito e de dois primeiros dígitos pouco confiáveis.
MIN_RECOMMENDED_SAMPLE = 1000


def _check_test(test: str) -> None:
    if test not in DIGIT_TESTS:
        raise ValueError(f"Teste inválido: {test!r}. Use um de {list(DIGIT_TESTS)}.")


def extract_digits(values, test: str = "first") -> np.ndarray:
    """Extrai o dígito (ou par de dígitos) de interesse de cada valor.

    Usa notação científica (``%.12e``), o que funciona para qualquer ordem de
    grandeza (0,00987 -> 98; 5e10 -> 50). Valores não positivos ou não finitos
    são descartados.
    """
    _check_test(test)
    arr = np.asarray(values, dtype=float).ravel()
    arr = np.abs(arr[np.isfinite(arr)])
    arr = arr[arr > 0]
    if arr.size == 0:
        return np.array([], dtype=int)

    significand = np.char.replace(np.char.mod("%.12e", arr), ".", "")
    two_digits = significand.astype("U2").astype(int)  # trunca nos 2 primeiros caracteres

    if test == "first":
        return two_digits // 10
    if test == "second":
        return two_digits % 10
    return two_digits


def expected_probabilities(test: str = "first") -> pd.Series:
    """Probabilidades teóricas da Lei de Benford (valores exatos, sem arredondar)."""
    _check_test(test)
    if test == "first":
        digits = np.arange(1, 10)
        probs = np.log10(1 + 1 / digits)
    elif test == "second":
        digits = np.arange(0, 10)
        first = np.arange(1, 10)[:, None]
        probs = np.log10(1 + 1 / (10 * first + digits)).sum(axis=0)
    else:
        digits = np.arange(10, 100)
        probs = np.log10(1 + 1 / digits)
    return pd.Series(probs, index=pd.Index(digits, name="digito"), name="esperado")


def benford_table(values, test: str = "first") -> pd.DataFrame:
    """Tabela observado x esperado por dígito."""
    digits = extract_digits(values, test)
    n = digits.size
    if n == 0:
        raise ValueError("Nenhum valor positivo e finito para analisar.")

    expected_p = expected_probabilities(test)
    counts = pd.Series(digits).value_counts().reindex(expected_p.index, fill_value=0)
    observed_p = counts / n
    diff_p = observed_p - expected_p

    # Z de Nigrini, com correção de continuidade 1/(2n) quando aplicável.
    std_err = np.sqrt(expected_p * (1 - expected_p) / n)
    correction = np.where(np.abs(diff_p) > 1 / (2 * n), 1 / (2 * n), 0.0)
    z = (np.abs(diff_p) - correction) / std_err

    table = pd.DataFrame(
        {
            "freq_observada": counts.astype(int),
            "pct_observado": observed_p,
            "freq_esperada": expected_p * n,
            "pct_esperado": expected_p,
            "dif_freq": counts - expected_p * n,
            "dif_pct": diff_p,
            "z": z,
        }
    )
    table.index.name = "digito"
    return table


def classify_mad(mad: float, test: str) -> str:
    """Classifica o MAD nas faixas de conformidade de Nigrini."""
    _check_test(test)
    for label, limit in zip(CONFORMITY_LABELS, DIGIT_TESTS[test].mad_limits):
        if mad <= limit:
            return label
    return CONFORMITY_LABELS[-1]


def summarize(table: pd.DataFrame, test: str) -> dict:
    """Estatísticas-resumo de uma tabela de Benford."""
    n = int(table["freq_observada"].sum())
    observed = table["freq_observada"].to_numpy(dtype=float)
    expected = table["freq_esperada"].to_numpy(dtype=float)

    chi2 = float(((observed - expected) ** 2 / expected).sum())
    dof = len(table) - 1
    mad = float(table["dif_pct"].abs().mean())

    return {
        "teste": test,
        "descricao": DIGIT_TESTS[test].label,
        "n": n,
        "chi2": chi2,
        "gl": dof,
        "chi2_critico_5pct": float(stats.chi2.ppf(0.95, dof)),
        "p_valor": float(stats.chi2.sf(chi2, dof)),
        "mad": mad,
        "conformidade": classify_mad(mad, test),
        "digitos_z_signif": int((table["z"] > Z_CRITICAL_5PCT).sum()),
        "digito_maior_desvio": int(table["dif_pct"].abs().idxmax()),
        "celulas_esperado_lt5": int((expected < 5).sum()),
        "amostra_pequena": n < MIN_RECOMMENDED_SAMPLE,
    }


@dataclass
class BenfordResult:
    test: str
    table: pd.DataFrame
    summary: dict


def analyze(values, test: str = "first") -> BenfordResult:
    """Executa um teste completo e devolve tabela + resumo."""
    table = benford_table(values, test)
    return BenfordResult(test=test, table=table, summary=summarize(table, test))


def analyze_all(values) -> dict[str, BenfordResult]:
    """Executa os três testes (1º dígito, 2º dígito e 2 primeiros dígitos)."""
    return {test: analyze(values, test) for test in DIGIT_TESTS}
