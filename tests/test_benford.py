import numpy as np
import pandas as pd
import pytest

from benford_bndes import data
from benford_bndes.benford import (
    DIGIT_TESTS,
    analyze,
    analyze_all,
    classify_mad,
    expected_probabilities,
    extract_digits,
)
from benford_bndes.synthetic import benford_sample, make_demo_dataframe, uniform_sample


@pytest.mark.parametrize("test", list(DIGIT_TESTS))
def test_expected_probabilities_sum_to_one(test):
    assert expected_probabilities(test).sum() == pytest.approx(1.0)


def test_expected_values_match_literature():
    first = expected_probabilities("first")
    second = expected_probabilities("second")
    assert first.loc[1] == pytest.approx(0.30103, abs=1e-5)
    assert first.loc[9] == pytest.approx(0.04576, abs=1e-5)
    assert second.loc[0] == pytest.approx(0.11968, abs=1e-5)
    assert second.loc[9] == pytest.approx(0.08500, abs=1e-4)


def test_extract_digits_handles_any_magnitude():
    values = [1234.56, 0.00987, 5e10, 1000, 99999.99, -250.0, 0, np.nan, np.inf]
    assert extract_digits(values, "first").tolist() == [1, 9, 5, 1, 9, 2]
    assert extract_digits(values, "second").tolist() == [2, 8, 0, 0, 9, 5]
    assert extract_digits(values, "first_two").tolist() == [12, 98, 50, 10, 99, 25]


def test_extract_digits_empty():
    assert extract_digits([0, np.nan], "first").size == 0


def test_benford_sample_conforms():
    res = analyze_all(benford_sample(20_000, seed=1))
    for test, r in res.items():
        assert r.summary["conformidade"] == "Conformidade próxima", test
        assert r.summary["p_valor"] > 0.001, test


def test_uniform_sample_does_not_conform():
    res = analyze(uniform_sample(5_000, seed=1), "first")
    assert res.summary["conformidade"] == "Não conformidade"
    assert res.summary["p_valor"] < 1e-10


def test_round_values_break_second_digit():
    values = np.concatenate([benford_sample(5_000, seed=2), np.full(2_000, 100_000.0)])
    res = analyze(values, "second")
    assert res.summary["digito_maior_desvio"] == 0
    assert res.summary["conformidade"] == "Não conformidade"


def test_chi2_matches_manual_computation():
    values = benford_sample(3_000, seed=3)
    res = analyze(values, "first")
    n = res.summary["n"]
    p_obs = res.table["pct_observado"].to_numpy()
    p_exp = res.table["pct_esperado"].to_numpy()
    # chi² = n * Σ (p_obs - p_exp)² / p_exp  (o notebook original reportava 100 * Σ(...), sem o fator n)
    assert res.summary["chi2"] == pytest.approx(n * np.sum((p_obs - p_exp) ** 2 / p_exp))
    assert res.summary["gl"] == 8


def test_all_digits_are_included_in_statistics():
    res = analyze(benford_sample(2_000, seed=4), "first_two")
    assert len(res.table) == 90 and res.summary["gl"] == 89


def test_classify_mad_boundaries():
    assert classify_mad(0.005, "first") == "Conformidade próxima"
    assert classify_mad(0.010, "first") == "Conformidade aceitável"
    assert classify_mad(0.014, "first") == "Conformidade marginal"
    assert classify_mad(0.020, "first") == "Não conformidade"


def test_empty_input_raises():
    with pytest.raises(ValueError):
        analyze([0, np.nan, np.inf], "first")


def test_invalid_test_name_raises():
    with pytest.raises(ValueError):
        expected_probabilities("third")


# ----------------------------------------------------------------- data.py
def test_normalize_columns_removes_newlines():
    df = pd.DataFrame(columns=["DESEMBOLSOS\n(R$)", " REGIÃO "])
    assert list(data.normalize_columns(df).columns) == ["DESEMBOLSOS (R$)", "REGIÃO"]


def test_is_multiple_of_and_remove_round_values():
    df = pd.DataFrame({data.VALUE_COL: [100000.0, 50000.0, 1234.56, 2000.0, 7713.07]})
    assert data.is_multiple_of(df[data.VALUE_COL], 1000).tolist() == [True, True, False, True, False]
    assert data.remove_round_values(df, 1000)[data.VALUE_COL].tolist() == [1234.56, 7713.07]


def test_load_csv_cleans_whitespace_and_columns(tmp_path):
    path = tmp_path / "base.csv"
    pd.DataFrame(
        {"REGIÃO": ["NORDESTE            ", "SUL                 "], "DESEMBOLSOS\n(R$)": [1500.5, 2000.0]}
    ).to_csv(path, sep=";", index=False)
    df = data.load_disbursements(path)
    assert df["REGIÃO"].tolist() == ["NORDESTE", "SUL"]
    assert data.VALUE_COL in df.columns


def test_load_excel(tmp_path):
    pytest.importorskip("openpyxl")
    path = tmp_path / "base.xlsx"
    pd.DataFrame({"REGIÃO": ["NORTE  "], "DESEMBOLSOS\n(R$)": [3000.0]}).to_excel(path, index=False)
    df = data.load_disbursements(path)
    assert df.loc[0, "REGIÃO"] == "NORTE"
    assert df.loc[0, data.VALUE_COL] == 3000.0


def test_missing_file_gives_helpful_message(tmp_path):
    with pytest.raises(FileNotFoundError, match="dadosabertos.bndes.gov.br"):
        data.load_disbursements(tmp_path / "nao_existe.xlsx")


def test_iter_subsets_yields_total_and_groups():
    df = make_demo_dataframe(n_per_group=10, seed=0)
    subsets = list(data.iter_subsets(df, ["REGIÃO", "SETOR BNDES"]))
    assert subsets[0][0] == "TODOS"
    assert len(subsets) == 1 + 5 * 4


def test_slugify():
    assert data.slugify("COMÉRCIO E SERVIÇOS | NORDESTE") == "comercio_e_servicos_nordeste"


def test_load_csv_brazilian_decimal_format(tmp_path):
    path = tmp_path / "br.csv"
    path.write_text('REGIÃO;"DESEMBOLSOS\n(R$)"\nSUL;"1.234,56"\nNORTE;"2000,00"\n', encoding="utf-8")
    df = data.load_disbursements(path)
    assert df[data.VALUE_COL].tolist() == [1234.56, 2000.0]
