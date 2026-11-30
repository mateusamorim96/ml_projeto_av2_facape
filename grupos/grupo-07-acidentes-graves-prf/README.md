# G07 — Acidentes graves nas rodovias federais de Pernambuco

> Projeto AV2 de Machine Learning · FACAPE 2026.2
> Pasta: `grupos/grupo-07-acidentes-graves-prf` · Entrega atual: E7 (artigo e slides)

**Em uma frase:** com os dados abertos da PRF de 2017 a 2025, treinamos modelos que estimam a chance de um acidente
numa rodovia federal de Pernambuco terminar com morto ou ferido grave, usando só o que se sabe **antes** do acidente
(local, horário, via e clima), para ajudar a PRF a escolher **onde e quando** reforçar a fiscalização.

## Integrantes

| Nome | Matrícula | Papel |
| ---- | --------- | ----- |
| João Matheus Ribeiro Soares | 25641 | grupo individual: dados, pipeline, modelagem, estatística, artigo, Docker e apresentação |

---

## 1. ODS, meta e problema

- **ODS:** 3 — Saúde e Bem-Estar
- **Meta:** 3.6 — reduzir pela metade as mortes e os ferimentos por acidentes em estradas
- **Problema:** a PRF prioriza a fiscalização pela **quantidade** de acidentes, que mistura ocorrências leves e graves.
  Nos dados de PE, a BR-101 tem 37% dos acidentes, mas a menor proporção de graves (26%); rodovias do interior como a
  BR-316 e a BR-424 passam de 49%. Contar acidentes aponta para lugares diferentes de medir gravidade.
- **Público/beneficiário:** usuários das rodovias federais de PE (beneficiários finais), equipes da PRF
  (usuárias da priorização) e serviços de resgate da região.

## 2. Decisão

> “Se o modelo indicar risco ≥ 0,424 (limiar que garante recall ≥ 0,70 na validação) para um trecho de rodovia em
> determinada faixa de horário, a coordenação operacional da PRF em PE incluirá esse trecho e horário como
> prioritários na escala de fiscalização do mês seguinte.”

- **Custo do falso positivo:** horas de efetivo deslocadas para um trecho/horário sem risco elevado.
- **Custo do falso negativo:** um trecho de risco alto fica sem reforço; o custo potencial é uma morte ou lesão grave.
  Por isso o limiar prioriza o recall.
- **Métrica principal:** AUC-PR. Um terço dos acidentes é grave: um modelo que sempre diz "não grave" teria 67% de
  acurácia sem servir para nada. A AUC-PR mede o quanto o modelo consegue colocar os graves no topo da lista.

## 3. Dados e licença

- **Fonte:** Polícia Rodoviária Federal — Dados Abertos, "Acidentes (Agrupados por ocorrência)", 2017–2025
  (<https://www.gov.br/prf/pt-br/acesso-a-informacao/dados-abertos/dados-abertos-da-prf>)
- **Data de acesso:** 2026-11-30 (sha256 de cada arquivo em `configs/base.yaml`)
- **Licença:** dados abertos governamentais (Decreto nº 8.777/2016): uso e redistribuição livres com citação da fonte
- **Volume:** 26.009 acidentes em PE × 30 colunas originais (15 usadas como atributo; 135 colunas após encoding)
- **Alvo:** `acidente_grave` = 1 se houve pelo menos um morto ou ferido grave (33,0% dos casos)
- **Sem dados pessoais:** a base por ocorrência não tem nome, CPF, placa, idade ou sexo.
- Detalhes em [`docs/dicionario-de-dados.md`](docs/dicionario-de-dados.md).

## 4. Como reproduzir

Comando único em ambiente limpo (baixa os dados oficiais, confere o sha256 e roda tudo):

```bash
docker build -t grupo-07 .
docker run --rm grupo-07
```

Para guardar as tabelas e figuras geradas na sua máquina:

```bash
docker run --rm -v "$PWD/data/raw:/app/data/raw" -v "$PWD/reports:/app/reports" -v "$PWD/experiments:/app/experiments" grupo-07
```

Sem Docker:

```bash
python3 -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m src.pipeline --config configs/base.yaml
```

- **Tempo estimado:** ~10 min em CPU de 4 núcleos (download ~1 min, busca de hiperparâmetros ~3 min,
  validação 5×10 ~5 min).
- **Dados manuais:** se o download automático falhar, baixe os 9 zips "Agrupados por ocorrência" (2017–2025) no portal
  da PRF e salve como `data/raw/datatran2017.zip` ... `data/raw/datatran2025.zip`.
- **Etapas isoladas:** `python -m src.pipeline --etapa dados|features|modelos|avaliacao`.
- **Saídas:** `reports/tables/` (CSV + LaTeX), `reports/figures/`, `reports/environment.json`, `experiments/runs.csv`.
- **EDA:** `notebooks/01-eda-acidentes-graves-pe.ipynb` (roda depois da etapa `dados`).
- **Semente:** 42 em `configs/base.yaml`, propagada para numpy, `PYTHONHASHSEED`, folds e modelos.

## 5. Resultados principais

Validação cruzada 5×10 em 2017–2024 (mesmos 50 folds para todos), métrica AUC-PR. Valores de
`reports/tables/tabela-cv-resumo.csv`, `tabela-testes-estatisticos.csv` e `tabela-teste-final.csv`.

| Modelo | AUC-PR (média ± desvio) | IC 95% (corrigido) | Diferença p/ o campeão: p (Wilcoxon / t corrigido, Holm) | AUC-PR no teste 2025 |
| ------ | ----------------------- | ------------------ | ---------------------------------------- | -------------------- |
| Random Forest (campeão na CV) | 0,471 ± 0,009 | [0,462; 0,480] | — | 0,498 |
| Gradient Boosting | 0,467 ± 0,009 | [0,458; 0,477] | < 0,001 / 0,13 → **empate prático** | 0,492 |
| Regressão logística | 0,463 ± 0,008 | [0,454; 0,471] | < 0,001 / 0,007 | 0,505 |
| Árvore rasa (baseline) | 0,416 ± 0,007 | [0,409; 0,424] | < 0,001 / < 0,001 | 0,454 |
| Dummy (prevalência) | 0,325 | — | < 0,001 / < 0,001 | 0,370 |

- Os três modelos superam o baseline interpretável em ~0,05 de AUC-PR e o acaso em ~0,14. Entre eles, a diferença é
  pequena: RF × GB não é significativa pelo teste corrigido, e no ano de teste a logística fica à frente.
- **No limiar de decisão** (escolhido no treino para recall 0,70), o modelo em 2025 detecta 67% dos acidentes graves
  com precisão de 0,44, marcando 56% dos acidentes como alerta.
- **O que mais pesa** (importância por permutação no teste): tipo de pista (pista simples), localização
  (longitude: interior × litoral) e fase do dia (noite).

Figuras: [comparação dos modelos](reports/figures/figura-comparacao-modelos.png) ·
[curvas PR no teste](reports/figures/figura-curvas-pr-teste.png) ·
[matriz de confusão](reports/figures/figura-matriz-confusao.png) ·
[importância](reports/figures/figura-importancia-atributos.png) ·
[subgrupos](reports/figures/figura-subgrupos.png). Protocolo e testes em
[`docs/decisoes-tecnicas.md`](docs/decisoes-tecnicas.md).

## 6. Limitações

- **Sinal moderado:** ROC-AUC 0,64. O modelo ajuda a ordenar trechos e horários por risco, mas não prevê se um
  acidente específico será grave.
- **Mudança no tempo:** a proporção de graves sobe de 27% (2017) para 37% (2025); o recall em 2025 (0,67) ficou um
  pouco abaixo da meta porque o limiar foi calibrado com anos anteriores. O limiar precisaria ser recalibrado a cada ano.
- **Só acidentes atendidos pela PRF** em rodovias federais; rodovias estaduais/municipais e ocorrências não registradas
  ficam de fora.
- **Sem volume de tráfego:** o modelo não sabe quantos veículos passam em cada trecho.
- **O modelo não prevê quantos acidentes vão acontecer**, só a gravidade de um acidente, dado o contexto.

## 7. Uso responsável

- **Não usar para:** decidir atendimento ou socorro de um acidente real, punir motoristas, prever acidentes
  individuais ou substituir a análise das equipes da PRF. É apoio ao planejamento da escala, não decisão automática.
- **Dados pessoais:** ausentes na base usada; nenhum registro individual é publicado (dados brutos fora do Git).
- **Desempenho por subgrupo:** desigual. Recall de 0,88 à noite e 0,98 em pista simples, mas 0,48 de dia e 0,43 em
  pista dupla (`reports/tables/tabela-subgrupos.csv`). Usado sem cuidado, o modelo concentraria a fiscalização à noite
  e em pista simples.
- **Uso de IA generativa:** o Claude (Anthropic) foi usado como assistente para escrever e revisar código, textos e a
  configuração do Docker. Cada número dos documentos sai das tabelas geradas pelo pipeline; o código foi executado e as
  saídas conferidas pelo integrante, que responde pelas escolhas e consegue explicar cada etapa.

## 8. Estrutura do repositório

```text
configs/base.yaml            semente, anos, sha256, atributos, grades de hiperparâmetros, protocolo
src/data/                    download (baixar.py) e leitura/padronização/alvo (carregar.py)
src/features/atributos.py    ColumnTransformer e indicadores de traçado (tudo dentro do Pipeline)
src/models/modelos.py        build_*() por família, busca de hiperparâmetros, log de runs
src/evaluation/              CV repetida, testes, limiar, figuras, erros (avaliacao.py) e tabelas (relatorios.py)
src/pipeline.py              ponto de entrada (o que o Docker executa)
notebooks/01-eda-*.ipynb     EDA com 5 visualizações
experiments/runs.csv         uma linha por combinação de hiperparâmetros testada
reports/                     tabelas, figuras e environment.json gerados
article/                     artigo (LaTeX) e referências
slides/                      apresentação (LaTeX/Beamer + PDF)
docs/                        proposta, dicionário de dados, decisões técnicas
```
