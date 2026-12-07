# Comparação estatística dos modelos (T15)

Na raiz do repositório, com as dependências instaladas e a base processada disponível:

```bash
python src/evaluation/testes_estatisticos.py
```

O comando gera os CSVs `t15_*.csv` em `reports/tables/` e o gráfico
`reports/figures/fig09_ap_t15.png`. As opções ficam em
[`configs/base.yaml`](../configs/base.yaml). A seção `evaluation` define
o número de reamostragens (`bootstrap_reps`, configurado em 10.000), quantos folds rodam em
paralelo (`jobs`) e a pasta de saída (`report_dir`). Para uma execução
de verificação, use outra pasta de saída para preservar os relatórios
do artigo. O caminho do parquet é definido em `data.path`.

A comparação usa os três pipelines e as grades de hiperparâmetros da T14,
sem a distância às vias do OSM, além do baseline de persistência (`alvo_t1`).
Os exemplos de 2023–2025 ficam reservados ao teste temporal da T14.
A validação usa automaticamente os dois anos mais recentes disponíveis
no período de treino configurado. No recorte atual, são 2021 e 2022.
Com 5 folds espaciais e 3 repetições, são 30 avaliações pareadas.
Cada treino externo usa anos anteriores ao validado e exclui os blocos
avaliados.
Blocos adjacentes podem ficar em conjuntos diferentes, pois não há uma
faixa de separação entre treino e validação.

Dentro de cada treino externo, o ano mais recente serve de validação para
a busca de hiperparâmetros em 3 folds espaciais. Cada ajuste interno usa
anos anteriores e exclui os blocos de sua validação. Selecionamos os
hiperparâmetros pela maior AP média interna e escolhemos o limiar que
maximiza F1 na curva precisão–revocação das previsões internas fora da
amostra. O modelo é então reajustado no treino externo inteiro. A tabela
de limiares registra os parâmetros, o limiar e a precisão e revocação
observadas na validação externa. Cada limiar pertence ao seu ajuste.

O resumo apresenta duas medidas distintas de average precision (AP):

- **AP média dos folds** (`media`): média das 30 APs calculadas
  separadamente para cada combinação de repetição, fold espacial e ano.
  A coluna `desvio_padrao` descreve a dispersão dessas 30 APs.
- **AP global média** (`ap_global_media`): em cada repetição, calcula-se
  uma única AP reunindo as previsões de todos os folds e dos dois anos de
  validação; depois, calcula-se a média das três APs globais.

O **IC de 95% corresponde à AP global média**, não à AP média dos folds.
Para calculá-lo, o bootstrap reamostra blocos espaciais nas previsões já
obtidas e recalcula a AP global média em cada amostra. No gráfico, as
barras representam a AP global média; as barras de erro representam esse
intervalo, também registrado em `ic95_inferior` e `ic95_superior`.

### Interpretação dos testes estatísticos

Friedman compara os ranks dos modelos nas 30 avaliações, e Nemenyi
ajusta os valores de *p* das seis comparações por pares. Essas avaliações
**não são 30 observações independentes**: os folds reutilizam dados de
treinamento, as repetições voltam a avaliar as mesmas células e os anos
compartilham células e histórico de treinamento. Também pode haver
dependência espacial entre blocos e temporal entre anos.

Por isso, os valores de *p* são **exploratórios**: seus níveis nominais
podem não estar calibrados para essa dependência e não sustentam, por si
sós, conclusões confirmatórias sobre diferenças entre modelos. O ajuste
de Nemenyi trata as comparações múltiplas, mas não elimina a dependência
entre avaliações. O delta de Cliff compara as distribuições das APs por
fold dos dois modelos: cada AP de um modelo é comparada com todas as APs
do outro, inclusive as de folds, anos ou repetições diferentes. Portanto,
ele trata essas distribuições como amostras não pareadas e não mede
diretamente as diferenças entre modelos no mesmo fold, ano e repetição.
Seu sinal indica a direção do efeito para o primeiro modelo do par, e sua
interpretação é exploratória. Uma análise confirmatória exigiria um desenho e um
procedimento de inferência adequados à dependência espacial e temporal.

O bootstrap não reajusta os
modelos nem estima a incerteza sobre novos anos. A avaliação reproduz a
ordem dos anos disponíveis no parquet. Uma previsão operacional também
dependeria das datas reais de publicação dos atributos defasados.

## Resultados para a T18

Os resultados abaixo e os arquivos associados usam 10.000 reamostragens
bootstrap.

Em 30 avaliações com separação por ano e bloco espacial, a Random Forest
teve a maior AP média por fold (0,199 ± 0,058), seguida de Gradient
Boosting (0,189 ± 0,053), regressão logística (0,159 ± 0,047) e persistência
(0,133 ± 0,046). A AP global média da Random Forest foi 0,172
(IC 95% de 0,147 a 0,201), frente a 0,135 (0,112 a 0,158) para a
persistência. O [gráfico](../reports/figures/fig09_ap_t15.png) e a
[tabela de resumo](../reports/tables/t15_resumo_modelos.csv) mostram o
resultado dos quatro modelos.

Na análise exploratória, Friedman apresentou resultado nominal abaixo de
5% (χ²(3) = 69,72, *p* = 4,90 × 10⁻¹⁵). No pós-teste de Nemenyi,
as comparações dos modelos treinados com a persistência também tiveram
valores nominais abaixo de 5% (maior *p* ajustado = 0,0195). Para Random Forest
em relação à persistência, o delta de Cliff foi +0,627, comparando as
distribuições de AP, sem usar o pareamento dos folds. A análise não
detectou diferença entre Random Forest e Gradient Boosting (*p* ajustado
= 0,805, delta de Cliff = +0,080 para a Random Forest). A
[tabela de comparações](../reports/tables/t15_comparacoes.csv) traz todos
os pares. Esses resultados não constituem confirmação estatística de
superioridade, devido à dependência entre folds e anos.

Os resultados da validação sugerem que os modelos treinados ordenam as
células por risco de desmatamento melhor que o baseline de persistência.
A Random Forest obteve a maior AP média por fold, mas a comparação
exploratória não detectou diferença em relação ao Gradient Boosting.
Esses resultados, por si só, não sustentam uma troca do modelo selecionado
na T14.

A distinção entre os protocolos deve aparecer no artigo. Esta comparação
usa validação em 2021–2022 com treino em anos anteriores e sem OSM. A T14
selecionou o campeão com validação espacial e reportou o teste temporal
de 2023–2025 separadamente.

Para referência, as medianas entre folds (limiar, precisão, revocação)
foram (0,574, 0,197, 0,386) para Random Forest e (0,581, 0,193, 0,339)
para Gradient Boosting. São três medianas marginais de ajustes distintos.
Os [limiares por fold](../reports/tables/t15_limiares.csv) são pontuações de
risco e não foram calibrados como probabilidades.
