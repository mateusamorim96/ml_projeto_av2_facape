# Interpretação do modelo e análise de erros

*Rascunho para a seção de Resultados/Discussão do artigo. Todos os números vêm de `reports/tables/` (gerados por `src/evaluation/interpretacao.py`); figuras 6 a 8 em `reports/figures/`.*

## O que o modelo usa

A importância por permutação do modelo campeão (Gradient Boosting; PR-AUC de 0,227 no teste de 2023–2025) mostra que a capacidade de ranquear o risco depende, sobretudo, do histórico de desmatamento da própria célula. Embaralhar o indicador de desmatamento no ano anterior reduz a PR-AUC em 0,078 (34% do valor obtido) e embaralhar o desmatamento acumulado a reduz em 0,062 (27%). Em seguida aparecem a vegetação nativa em t−2 (queda de 0,013), a distância à via principal (0,009) e os focos de queimada num raio de 5 km (0,004). Os focos dentro da própria célula e a precipitação não alteram o desempenho quando embaralhados (Figura 6).

A regressão logística, interpretável por construção, confirma o sentido dessas relações. Com atributos padronizados, o aumento de um desvio-padrão no desmatamento do ano anterior multiplica a chance estimada por 1,56 e no desmatamento acumulado por 1,41, enquanto o aumento de um desvio-padrão na distância à via principal a multiplica por 0,71 — isto é, células mais próximas de estradas têm maior risco. Focos num raio de 5 km (× 1,12) e vegetação nativa (× 1,09) têm efeitos positivos menores. Esses resultados são coerentes com a literatura sobre os vetores do desmatamento na Caatinga, que aponta a expansão a partir de áreas já abertas e o acesso viário como fatores associados à supressão da vegetação.

Dois resultados merecem leitura cuidadosa. Primeiro, a dependência do histórico explica por que a regra de persistência já é um baseline forte (PR-AUC de 0,149): o ganho do modelo (0,227) vem de combinar esse histórico com o contexto da paisagem, e não de substituí-lo. Segundo, a precipitação recebeu coeficiente positivo na logística mas importância nula no modelo campeão; como a chuva varia muito mais entre anos do que entre células vizinhas (resolução do CHIRPS de cerca de 5,5 km), seu efeito se confunde com o ano e não ajuda a ordenar as células dentro de um mesmo ano.

## Desempenho por subgrupo

Como o recorte contempla apenas dois municípios, não foi feita análise por porte de município; a comparação pertinente é entre Petrolina e Juazeiro, complementada pela comparação entre os anos do teste.

Em Petrolina a PR-AUC é maior (0,245) que em Juazeiro (0,189), mas a prevalência também é bem maior (12,9% contra 4,4%). Em relação ao acaso, o modelo discrimina melhor em Juazeiro (4,3 vezes a prevalência) do que em Petrolina (1,9 vez). No limiar escolhido na validação, a precisão é praticamente a mesma nos dois municípios (0,21 e 0,22), mas o recall é menor em Juazeiro (0,36 contra 0,51), de modo que uma fiscalização guiada pelo modelo deixaria de sinalizar proporcionalmente mais desmatamentos em Juazeiro. Entre os anos de teste, o desempenho foi melhor em 2024 (PR-AUC de 0,289), o ano com maior prevalência (10,5%), e menor em 2025 (0,206) (Figura 7).

## Três casos analisados

**Falso positivo.** A célula de maior pontuação sem desmatamento (Petrolina, 2023; pontuação 0,96) havia sido desmatada no ano anterior, tinha seis focos de queimada num raio de 5 km e 82% de vegetação nativa remanescente. É o padrão típico de uma frente ativa de desmatamento que, naquele ano, não avançou sobre a célula: o modelo acerta o contexto, mas o evento não se repetiu.

**Falso negativo.** A célula de menor pontuação entre as desmatadas (Juazeiro, 2023; pontuação 0,03) não tinha histórico de desmatamento, nenhum foco por perto, estava a 14,6 km da via principal e, segundo o MapBiomas, 0% de vegetação nativa em t−2. A combinação "sem vegetação nativa" e "com supressão registrada pelo PRODES" sugere divergência entre as duas fontes de mapeamento, que usam métodos e escalas distintos. Esse tipo de célula não é raro: 8,2% dos positivos da base têm até 5% de vegetação nativa segundo o MapBiomas. A divergência entre os produtos de sensoriamento remoto é, portanto, uma possível explicação para parte dos falsos negativos, a ser investigada, e não apenas uma limitação do modelo.

**Caso limítrofe.** A célula com pontuação mais próxima do limiar (Petrolina, 2024; 0,721) tinha 54% da área já desmatada, 58% de vegetação nativa e estava a 3,1 km da via principal — valores próximos à mediana das células que desmataram no treino. Não houve desmatamento naquele ano. Casos assim mostram que a decisão perto do limiar é intrinsecamente incerta e justificam tratar a saída do modelo como priorização para análise por imagem, e não como indicação de infração.

O mapa do risco médio previsto no período de teste (Figura 8) mostra o risco concentrado na porção norte e oeste do recorte (Petrolina), onde também se concentram os desmatamentos observados, e risco baixo em grande parte do leste e do sul.

## Limitações e ameaças à validade

- **Dependência do histórico:** o modelo aprende sobretudo onde o desmatamento já ocorre; ele tende a não antecipar novas frentes em áreas sem histórico (como no falso negativo analisado).
- **Divergência entre fontes:** PRODES e MapBiomas usam métodos e escalas distintos; células com supressão no PRODES e sem vegetação nativa no MapBiomas podem introduzir ruído no rótulo e nos atributos.
- **Mudança de metodologia do PRODES Caatinga:** a série histórica de 2000 a 2022 foi produzida retroativamente e divulgada em 2023, com incrementos em intervalos irregulares até 2016 (não há incremento publicado para 2015) e anuais a partir de então. Por isso os rótulos começam em 2017, e o indicador de desmatamento no ano anterior para o alvo de 2017 herda o incremento de 2016, que acumula dois anos. Atualizações futuras da série podem alterar polígonos já publicados.
- **Autocorrelação espacial:** mitigada com validação por blocos de 10 km, mas não eliminada; células vizinhas no teste não são independentes.
- **Pontuação não calibrada:** o uso de pesos de classe infla as pontuações; o limiar c = 0,72 é um ponto de corte na escala do modelo, não uma probabilidade de 72%.
- **Malha viária fixa (2020):** a ablação não mostrou diferença detectável no teste com e sem a distância à via principal (intervalo de confiança do ganho incluindo zero), o que reduz a preocupação com vazamento temporal, mas a variável não reflete a abertura de novas estradas.
- **Validade externa:** o estudo cobre dois municípios do Sertão do São Francisco; os resultados não se generalizam automaticamente para outras regiões da Caatinga.
