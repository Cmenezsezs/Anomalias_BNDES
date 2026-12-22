# Lei de Benford aplicada aos desembolsos do BNDES

Projeto de **triagem estatística de anomalias** nos desembolsos do BNDES (base *Desembolsos Mensais*, ano 2020)
usando a **Lei de Benford**: em muitos conjuntos de valores monetários que cobrem várias ordens de grandeza,
o dígito inicial *d* aparece com probabilidade `log10(1 + 1/d)` (≈ 30,1% para o dígito 1 e ≈ 4,6% para o 9).
Desvios grandes e sistemáticos podem sinalizar dados manipulados, erros de registro ou valores padronizados.

> ⚠️ **Desvio de Benford não é prova de fraude.** É um indicador para priorizar auditorias. Veja
> [Limitações](#limitações-e-uso-responsável).

## O que o projeto faz

1. **Análise exploratória** da base (estatísticas descritivas, valores mais repetidos, participação de valores
   redondos, distribuição em escala log, totais por categoria).
2. **Três testes de dígitos**: primeiro dígito, segundo dígito e dois primeiros dígitos.
3. **Estatísticas de aderência** por teste: χ² com valor-p, MAD com as faixas de conformidade de Nigrini (2012)
   e estatística Z por dígito (com correção de continuidade).
4. **Subconjuntos** (por padrão, região × setor BNDES), com correção de Bonferroni para múltiplos testes.
5. **Teste de sensibilidade** removendo valores redondos (`--round-base`).
6. **Validação com dados sintéticos** (Benford, uniforme e Benford com anomalias injetadas).

## Estrutura

```
.
├── benford_bndes/          # pacote Python
│   ├── benford.py          # núcleo: dígitos, distribuição esperada, χ², MAD, Z
│   ├── data.py             # leitura/limpeza (xlsx/csv), filtros, subconjuntos
│   ├── eda.py              # análise exploratória e gráficos
│   ├── plots.py            # gráficos de Benford e mapas de calor
│   └── synthetic.py        # geradores de dados sintéticos
├── scripts/run_analysis.py # pipeline de linha de comando
├── notebooks/analise_benford.ipynb
├── tests/test_benford.py   # testes automatizados (pytest)
├── data/                   # coloque a base em data/raw/ (não versionada)
└── outputs/                # resultados gerados (não versionados)
```

## Instalação

```bash
git clone https://github.com/<seu-usuario>/benford-bndes-desembolsos.git
cd benford-bndes-desembolsos
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
```

## Dados

Baixe a base **Desembolsos Mensais** em <https://dadosabertos.bndes.gov.br> e salve em `data/raw/`
(detalhes em [`data/README.md`](data/README.md)).

## Uso

```bash
# 1) Teste rápido com dados sintéticos (não precisa da base)
python scripts/run_analysis.py --demo --round-base 1000

# 2) Base real
python scripts/run_analysis.py --input data/raw/BASE_DE_DADOS_DESEMBOLSO_2020.xlsx

# 3) Base real + variante sem valores múltiplos de 1.000 (análise de sensibilidade)
python scripts/run_analysis.py --input data/raw/BASE_DE_DADOS_DESEMBOLSO_2020.xlsx --round-base 1000
```

Opções úteis: `--min-value` (padrão 1000), `--min-n` (mínimo de observações por subconjunto, padrão 100),
`--group-by` (padrão `REGIÃO` `SETOR BNDES`), `--no-eda`, `--no-subset-plots`. Use `--help` para a lista completa.

### Saídas (em `outputs/`)

| Arquivo | Conteúdo |
|---|---|
| `resumo_benford.csv` | uma linha por variante × subconjunto × teste: n, χ², gl, valor-p, valor-p Bonferroni, MAD, conformidade, dígito de maior desvio, alertas |
| `tabelas_digitos.csv` | observado × esperado × Z de cada dígito, para todos os subconjuntos |
| `figures/benford/<variante>/*.png` | painel com os 3 testes por subconjunto (barras vermelhas: \|z\| > 1,96) |
| `figures/heatmap_mad_*.png` | MAD por região × setor |
| `eda/` | estatísticas descritivas, valores mais repetidos, valores redondos, gráficos exploratórios |

### Como biblioteca / notebook

```python
from benford_bndes import data
from benford_bndes.benford import analyze_all

df = data.load_disbursements("data/raw/BASE_DE_DADOS_DESEMBOLSO_2020.xlsx")
base = data.filter_values(df, min_value=1000)
results = analyze_all(base[data.VALUE_COL])
results["first"].table     # tabela por dígito
results["first"].summary   # χ², p-valor, MAD, conformidade...
```

## Metodologia

* **Esperado**: 1º dígito `log10(1+1/d)`; 2º dígito `Σ_{k=1..9} log10(1+1/(10k+d))`; dois primeiros dígitos
  `log10(1+1/d)`, d = 10…99 (valores exatos, não arredondados).
* **χ²** = `Σ (O − E)² / E` sobre as contagens, com gl = nº de categorias − 1 (8, 9 e 89). Com amostras grandes
  o χ² rejeita até desvios irrelevantes; por isso o **MAD** é o indicador principal.
* **MAD** = média de `|p_obs − p_esp|`. Faixas de Nigrini:

  | Teste | Próxima | Aceitável | Marginal | Não conformidade |
  |---|---|---|---|---|
  | 1º dígito | ≤ 0,006 | ≤ 0,012 | ≤ 0,015 | > 0,015 |
  | 2º dígito | ≤ 0,008 | ≤ 0,010 | ≤ 0,012 | > 0,012 |
  | 2 primeiros dígitos | ≤ 0,0012 | ≤ 0,0018 | ≤ 0,0022 | > 0,0022 |

* **Z por dígito**: `(|p_obs − p_esp| − 1/(2n)) / sqrt(p_esp(1 − p_esp)/n)`; |z| > 1,96 indica desvio
  significativo a 5% para aquele dígito.
* **Filtro `valor ≥ 1000`**: escolha de projeto para garantir ao menos 4 dígitos inteiros e reduzir o efeito de
  ajustes de valor muito baixo. Não é uma exigência da Lei de Benford.

## Correções em relação ao notebook original

| # | Problema no notebook | Correção |
|---|---|---|
| 1 | O "Parâmetro" impresso era `100 · Σ(p_obs − p_esp)²/p_esp`, ou seja, `100·χ²/n`. Não é comparável a valores críticos e muda com o tamanho da amostra. | χ² verdadeiro (`n · Σ…`), com gl, valor-p e valor crítico; MAD adicionado. |
| 2 | O laço `for i in range(1, 10)` usava só as 9 primeiras linhas da tabela: no **2º dígito** descartava o dígito 9 e, nos **dois primeiros dígitos**, calculava só 10–18 (o "1,33" reportado ignorava 81 das 90 categorias). | Estatísticas calculadas sobre todas as categorias. |
| 3 | `random` era importado só em células posteriores; `get_random_data`/`get_benford_data` davam `NameError` fora de ordem. | Geradores em `synthetic.py` com `numpy.random.default_rng` e semente. |
| 4 | `get_benford_data` usava `range(1, n)` (perdia uma observação por dígito) e gerava só números de 4 dígitos. | Amostra log-uniforme, que segue Benford exatamente. |
| 5 | Primeiro/segundo dígito via `str(n)[0]`/`str(n)[1]`: quebra com notação científica (`1e+16`), números < 1 (`'0.8'`) e inteiros de 1 dígito. | Extração por notação científica, válida para qualquer magnitude. |
| 6 | Probabilidades de Benford digitadas à mão e arredondadas. | Calculadas por fórmula (exatas). |
| 7 | Nome de coluna `'DESEMBOLSOS\n(R$)'` e valores com espaços (`'NORDESTE            '`) espalhados pelo código. | Normalização na leitura (`DESEMBOLSOS (R$)`, `NORDESTE`). |
| 8 | Caminho do arquivo fixo → `FileNotFoundError`; células seguintes quebravam em cascata. | `--input`, mensagem de erro com instruções de download e modo `--demo`. |
| 9 | Código de 20 subconjuntos × 3 testes copiado e colado. | Laço único em `run_analysis.py`, gerando CSVs e figuras. |
| 10 | `ANO` e `MUNICÍPIO - CÓDIGO` tratados como variáveis numéricas nas estatísticas descritivas. | Descritivas só para desembolsos; códigos tratados como categorias. |
| 11 | Gráficos por categoria: com > 12 categorias o `plt.bar` era desenhado duas vezes; `MUNICÍPIO` (4.273 categorias) ilegível; `unique()` + filtro O(n·k). | `groupby`, top-N, barras horizontais. |
| 12 | Histogramas/violinos com cortes arbitrários (`!= 100000`, `< 100000`) e gráfico de Benford em ANSI no terminal. | Escala log10; gráficos de barras (observado) × linha (esperado) salvos em PNG. |
| 13 | Dezenas de testes simultâneos sem correção. | Valor-p com correção de Bonferroni. |

## Leitura dos resultados do notebook original

O que os próprios resultados do notebook mostram (base de 2020, Nordeste, valores ≥ R$ 1.000):

* Os valores mais frequentes da base são **padronizados**: R$ 100.000 (2.034 ocorrências), R$ 50.000 (1.992),
  R$ 200.000 (1.198), R$ 150.000 (1.136) e R$ 30.000 (926).
* No setor *Comércio e Serviços* (n = 4.419), o 2º dígito `0` aparece em 20,39% das linhas (esperado: 12,0%) e há
  picos nos pares 10, 20, 30, 50, 60, 70 e 80. Em *Agropecuária*, o par `50` tem 4,22% (esperado: 0,86%).
* Esse padrão é típico de **valores arredondados/limites de produto**, e não necessariamente de manipulação.
  Para separar as hipóteses, rode com `--round-base 1000` e compare as variantes `completo` e `sem_redondos_1000`.

> Os números acima vêm do notebook original; este repositório **não inclui os dados** e os resultados reais
> devem ser regenerados por você com `scripts/run_analysis.py`.

## Limitações e uso responsável

* **Natureza dos dados**: as linhas são desembolsos **agregados** (por município, setor, instrumento, mês…),
  não transações individuais. Somas e agregações podem afastar os dados de Benford sem qualquer irregularidade.
* **Valores padronizados** (tetos, parcelas fixas, produtos com valor-padrão) violam a premissa de números não
  atribuídos, e levam a falsos positivos.
* **Tamanho de amostra**: com poucas centenas de observações os testes de 2º dígito e de dois primeiros dígitos
  são instáveis, e as faixas de MAD de Nigrini pressupõem amostras grandes. Os campos `amostra_pequena` e
  `celulas_esperado_lt5` no resumo sinalizam esses casos. Mesmo dados genuinamente Benford com n ≈ 1.500 podem
  cair em "marginal" no teste de dois primeiros dígitos.
* **Testes múltiplos**: com 20 subconjuntos × 3 testes, alguns rejeições ocorrem por acaso; use o valor-p de
  Bonferroni e o MAD em conjunto.
* Resultados indicam **onde olhar**, não quem fraudou. Qualquer conclusão exige análise adicional dos registros.

## Testes

```bash
pytest
```

Cobrem: distribuições esperadas, extração de dígitos em diferentes magnitudes, conformidade de dados Benford,
não conformidade de dados uniformes, detecção de valores redondos, equivalência do χ² com o cálculo manual,
leitura de xlsx/csv (incluindo formato numérico brasileiro) e limpeza de colunas.

## Referências

* Nigrini, M. J. (2012). *Benford's Law: Applications for Forensic Accounting, Auditing, and Fraud Detection*. Wiley.
* Benford, F. (1938). The law of anomalous numbers. *Proceedings of the American Philosophical Society*, 78(4).
* BNDES — Dados Abertos: <https://dadosabertos.bndes.gov.br>

## Licença

MIT — veja [`LICENSE`](LICENSE).
