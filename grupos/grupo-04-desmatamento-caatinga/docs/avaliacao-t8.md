# Avaliação estatística (T8)

A avaliação lê `data/processed/base_celula_ano.parquet`. Com o ambiente do projeto instalado, execute:

```bash
python src/evaluation/testes_estatisticos.py
```

Por padrão, avalia o baseline de persistência (`alvo_t1`). Para também testar três modelos ilustrativos:

```bash
python src/evaluation/testes_estatisticos.py --modelos-exemplo
```

Use `--base` e `--saida` para alterar os caminhos, `--seed` para a semente e `--bootstrap` para o número de amostragens. O script salva em `reports/tables/` quatro arquivos CSV: resultados por fold, resumo dos modelos, Friedman e comparações por pares. Com apenas o baseline, as tabelas de comparação ficam vazias. Os modelos de exemplo não substituem os modelos finais da equipe. O gráfico previsto na issue T8 fica para uma etapa posterior.

São usadas cinco partições por bloco espacial, repetidas três vezes, compartilhadas entre modelos. Para cada partição avaliam-se os anos de 2021 a 2025 separadamente, treinando somente em anos anteriores e em blocos fora da validação: são 75 avaliações por modelo. A distância às vias é excluída para não usar a malha de janeiro de 2020 nos exemplos históricos anteriores. Este desenho avalia anos futuros em blocos não vistos no treino; blocos adjacentes ainda podem estar em conjuntos diferentes, sem zona de proteção.

A métrica é average precision (AP), não a área trapezoidal da curva precisão–revocação (precision-recall). A tabela contém média e desvio-padrão das 75 APs. O intervalo de 95% usa percentis de bootstrap dos blocos sobre previsões fora da amostra já calculadas: em cada repetição calcula-se a AP global ponderada de todos os anos avaliados e tira-se a média das três APs. Assim, o intervalo se refere à média das APs globais, não à média das 75 APs. O bootstrap não reajusta os modelos e não captura toda a incerteza do treinamento ou da seleção de folds; sua interpretação também depende da independência aproximada entre blocos e não mede incerteza sobre anos futuros.

Friedman, Nemenyi e delta de Cliff são calculados quando há modelos suficientes. Como folds repetidos e anos compartilham dados e não são blocos independentes, seus p-valores são **exploratórios**, não evidência confirmatória. Nemenyi fornece p-valores ajustados para comparações múltiplas; o delta de Cliff compara distribuições de scores de folds como amostras não pareadas e não mede diretamente a diferença pareada. A inferência definitiva e o desenho espacial-temporal devem ser acordados antes da T15.
