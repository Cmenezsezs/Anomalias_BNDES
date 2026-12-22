"""Carregamento, limpeza e filtros da base de desembolsos do BNDES."""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Iterator

import numpy as np
import pandas as pd

VALUE_COL = "DESEMBOLSOS (R$)"

DOWNLOAD_HINT = (
    "Baixe a base 'Desembolsos Mensais' no portal de dados abertos do BNDES "
    "(https://dadosabertos.bndes.gov.br) e salve em data/raw/. "
    "Para testar o pipeline sem dados reais, use a opção --demo."
)


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Remove quebras de linha e espaços extras dos nomes de colunas.

    Ex.: ``'DESEMBOLSOS\\n(R$)'`` -> ``'DESEMBOLSOS (R$)'``.
    """
    df = df.copy()
    df.columns = [re.sub(r"\s+", " ", str(c)).strip() for c in df.columns]
    return df


def _strip_strings(df: pd.DataFrame) -> pd.DataFrame:
    """Remove espaços das células de texto (ex.: 'NORDESTE            ' -> 'NORDESTE')."""
    for col in df.select_dtypes(include=["object", "string"]).columns:
        df[col] = df[col].map(lambda v: v.strip() if isinstance(v, str) else v)
    return df


def _find_value_column(df: pd.DataFrame) -> str:
    if VALUE_COL in df.columns:
        return VALUE_COL
    candidates = [c for c in df.columns if "DESEMBOLSO" in c.upper()]
    if len(candidates) == 1:
        return candidates[0]
    raise KeyError(
        f"Coluna de desembolsos não encontrada. Colunas disponíveis: {list(df.columns)}"
    )


def _read_csv(path: Path) -> pd.DataFrame:
    """Lê CSV detectando o separador (; ou ,) sem depender do sniffer do pandas,
    que falha com cabeçalhos entre aspas contendo quebra de linha."""
    for encoding in ("utf-8-sig", "latin-1"):
        try:
            sample = path.read_text(encoding=encoding)[:20_000]
            break
        except UnicodeDecodeError:
            continue
    sep = ";" if sample.count(";") > sample.count(",") else ","
    return pd.read_csv(path, sep=sep, encoding=encoding)


def load_disbursements(path: str | Path, sheet_name: int | str = 0) -> pd.DataFrame:
    """Lê a base (xlsx/xls/csv), padroniza colunas e garante a coluna de valores numérica."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {path}\n{DOWNLOAD_HINT}")

    suffix = path.suffix.lower()
    if suffix in {".xlsx", ".xlsm", ".xls"}:
        df = pd.read_excel(path, sheet_name=sheet_name)
    elif suffix == ".csv":
        df = _read_csv(path)
    else:
        raise ValueError(f"Formato não suportado: {suffix}. Use .xlsx, .xls ou .csv.")

    df = _strip_strings(normalize_columns(df))
    value_col = _find_value_column(df)
    if value_col != VALUE_COL:
        df = df.rename(columns={value_col: VALUE_COL})
    if not pd.api.types.is_numeric_dtype(df[VALUE_COL]):  # formato brasileiro: 1.234,56
        df[VALUE_COL] = df[VALUE_COL].astype(str).str.replace(".", "", regex=False).str.replace(",", ".", regex=False)
    df[VALUE_COL] = pd.to_numeric(df[VALUE_COL], errors="coerce")
    return df


def filter_values(df: pd.DataFrame, min_value: float = 1000, value_col: str = VALUE_COL) -> pd.DataFrame:
    """Mantém apenas valores >= ``min_value`` (descarta NaN e valores pequenos).

    O corte em 1.000 é uma escolha de projeto: garante pelo menos 4 dígitos inteiros
    e evita que valores muito pequenos (frequentemente ajustes) distorçam os testes
    de 2º dígito e de dois primeiros dígitos.
    """
    return df[df[value_col] >= min_value]


def is_multiple_of(values, base: float) -> np.ndarray:
    """Máscara booleana: o valor é múltiplo de ``base`` (tolerância para ponto flutuante)."""
    arr = np.asarray(values, dtype=float)
    remainder = np.mod(arr, base)
    return np.isclose(remainder, 0.0, atol=1e-6) | np.isclose(remainder, base, atol=1e-6)


def remove_round_values(df: pd.DataFrame, base: float = 1000, value_col: str = VALUE_COL) -> pd.DataFrame:
    """Remove linhas cujo valor é múltiplo de ``base`` (teste de sensibilidade a valores redondos)."""
    return df[~is_multiple_of(df[value_col], base)]


def iter_subsets(df: pd.DataFrame, group_cols: list[str]) -> Iterator[tuple[str, dict, pd.DataFrame]]:
    """Itera sobre o conjunto completo e sobre cada combinação de ``group_cols``.

    Devolve ``(rótulo, {coluna: valor}, sub-DataFrame)``.
    """
    yield "TODOS", {c: "TODOS" for c in group_cols}, df
    if not group_cols:
        return
    for keys, sub in df.groupby(group_cols, sort=True):
        keys = keys if isinstance(keys, tuple) else (keys,)
        yield " | ".join(map(str, keys)), dict(zip(group_cols, keys)), sub


def slugify(text: str) -> str:
    """Transforma texto em nome de arquivo seguro (ASCII, minúsculo, com '_')."""
    ascii_text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", ascii_text.lower()).strip("_") or "item"
