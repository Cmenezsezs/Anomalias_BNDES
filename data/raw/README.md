# Dados

Os dados **não são versionados** neste repositório.

1. Acesse o portal de dados abertos do BNDES: <https://dadosabertos.bndes.gov.br>
2. Abra o conjunto **Desembolsos Mensais** e baixe a base (o projeto original usou o arquivo de 2020,
   `BASE DE DADOS DESEMBOLSO_2020.xlsx`).
3. Salve o arquivo em `data/raw/`.

Formatos aceitos: `.xlsx`, `.xls` e `.csv`. Nomes de colunas com quebra de linha
(ex.: `DESEMBOLSOS\n(R$)`) e espaços sobrando nos valores de texto (ex.: `NORDESTE            `)
são tratados automaticamente.
