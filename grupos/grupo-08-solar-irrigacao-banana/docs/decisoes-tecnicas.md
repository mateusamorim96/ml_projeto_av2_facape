# Decisões Técnicas — G08

> Registro objetivo das decisões metodológicas do projeto de previsão de geração solar (4,4 kWp) para acionamento de motobomba de 2 cv (1,47 kW) na irrigação de banana Pacovan no Vale do São Francisco.

## 1. Protocolo de validação (E5)

| Item | Decisão |
| ---- | ------- |
| Split externo (holdout) | Divisão cronológica estrita: primeiros 80% (`14.035` horas, jan/2024 a ago/2025) para treino/CV e últimos 20% (`3.509` horas, ago/2025 a dez/2025) para teste cego, sem embaralhamento (`estratificar: false`). |
| Esquema de CV | `TimeSeriesSplit(n_splits=5)` com janelas expansivas sobre o conjunto de treino (`14.035` horas), respeitando a causalidade temporal. |
| Folds compartilhados entre modelos | Sim — os mesmos 5 blocos temporais foram aplicados exatamente a todas as 4 abordagens. |
| Transformações | Encapsuladas dentro de `sklearn.pipeline.Pipeline` (`ColumnTransformer` com `SimpleImputer(strategy="median")` e `StandardScaler` apenas no `Ridge`), com `.fit()` executado exclusivamente dentro de cada fold de treino. |
| Ajuste de hiperparâmetros | Busca em grade (`GridSearchCV`) com validação cruzada interna `TimeSeriesSplit(n_splits=3)` e métrica `neg_mean_absolute_error` restrita ao treino (`seed=42`). |
| Métrica de seleção | **MAE (Erro Absoluto Médio, em kW)** como métrica principal por medir o erro diretamente na escala física da potência exigida pela motobomba (`1,47 kW`), acompanhada de RMSE, $R^2$ e precisão operacional no limite inferior de 95%. |

## 2. Modelos comparados

| Família | Implementação | Justificativa | Hiperparâmetros testados |
| ------- | ------------- | ------------- | ------------------------ |
| Baseline | `PersistenceRegressor` ($\hat{y}_t = y_{t-1}$) | Referência causal mínima para séries horárias; exige que qualquer modelo de ML supere a inércia de 1 hora. | Nenhum (`{}`) |
| Família 1 (Linear regularizado) | `Ridge(random_state=42)` com `StandardScaler` | Modelo linear interpretável com regularização L2 para lidar com colinearidade entre irradiância global, céu limpo e defasagens. | `alpha`: `[0.1, 1.0, 10.0, 100.0]` (selecionado: `10.0`) |
| Família 2 (Bagging de árvores) | `RandomForestRegressor(random_state=42)` | Captura não linearidades entre irradiância, derating térmico (`T2M`) e ciclo horário sem exigir escalonamento, reduzindo variância por agregação. | `n_estimators`: `[100, 200]`, `max_depth`: `[8, 16, None]` (selecionado: `n_estimators=200, max_depth=None`) |
| Família 3 (Gradient Boosting) | `HistGradientBoostingRegressor(random_state=42)` | Boosting baseado em histogramas, rápido em séries tabulares e capaz de modelar interações abruptas de nebulosidade (`ALLSKY_KT`). | `learning_rate`: `[0.03, 0.1]`, `max_depth`: `[5, 10]` (selecionado: `learning_rate=0.1, max_depth=10`) |

## 3. Teste estatístico (E5)

- **Teste escolhido:** Teste não paramétrico global de **Friedman** seguido do pós-teste de comparações múltiplas de **Nemenyi** ($\alpha = 0,05$) sobre os 5 folds do `TimeSeriesSplit`, complementado pelo teste pareado de **Wilcoxon** nos resíduos absolutos das `3.509` horas do teste hold-out (`reports/tables/e4_teste_estatistico_friedman_nemenyi.csv`).
- **Por que esse teste:** Comparação simultânea de $k = 4$ modelos avaliados nos mesmos $N = 5$ blocos temporais pareados, sem assumir normalidade dos erros entre regimes sazonais distintos.
- **Correção múltipla:** Controle familiar via amplitude studentizada de Nemenyi, resultando em Distância Crítica $CD = 2,0976$ ($\alpha = 0,05$).
- **Tamanho de efeito:** $d$ de Cohen pareado e redução percentual de MAE em relação ao baseline (`Random Forest`: redução de `56,32%` no MAE CV e $d = 4,28$; `HistGradientBoosting`: redução de `55,68%` e $d = 4,21$).
- **Intervalo de confiança:** IC 95% paramétrico sobre a média dos folds ($\bar{x} \pm 1,96 \cdot s / \sqrt{5}$) para comparação de CV e quantil empírico de 5% dos resíduos fora da amostra (`-0,3377 kW` no `Random Forest`) para o limite inferior de segurança na decisão de bombeamento.

## 4. Decisões de dados

| Decisão | Alternativa rejeitada | Evidência |
| ------- | --------------------- | --------- |
| Descarte de 4 colunas do ONS (`geracao_pe_mw`, `capacidade_pe_mw`, `fator_capacidade`, `usinas_ativas`) antes da modelagem | Manter variáveis do ONS como preditoras | Essas colunas participam diretamente da definição determinística do alvo (`potencia_kw = 4,4 * FC_t`), causando vazamento perfeito (`R2 -> 1.0`). |
| Divisão cronológica 80/20 antes da criação de scaler/imputer | `KFold` aleatório ou `train_test_split(..., shuffle=True)` | Embaralhar horas adjacentes permitiria que o modelo visse $t+1$ para prever $t$, subestimando artificialmente o erro de previsão (`reports/tables/e3_split_temporal.csv`). |
| Inclusão de atributos físicos (`razao_ceu_limpo`, `periodo_diurno`) e defasagens causais (`t-1`) | Usar apenas variáveis meteorológicas brutas no instante $t$ | A inércia atmosférica de 1 hora e a fração de céu limpo capturam transições de nuvens (`reports/tables/e5_importancia_atributos.csv`). |
| Estratificação da avaliação de erros por turno diurno (07h–17h) e nebulosidade na E5 | Reportar exclusivamente o MAE global de 24 horas | Quase metade da série é noturna (`potencia_kw = 0`), onde qualquer modelo acerta com erro próximo de zero e dilui o MAE global (`reports/tables/e5_erros_estratificados_regime.csv`). |

## 5. Decisões descartadas (e por quê)

- **Manter apenas o baseline de persistência:** Descartado porque a persistência sofre atraso sistemático nas rampas da manhã (07h–09h) e da tarde (15h–17h), liberando apenas `286` horas seguras de bombeamento (`27,0%` das janelas úteis), contra `775` horas (`72,2%`) no `Random Forest` (`reports/tables/e4_regra_decisao_operacional.csv`).
- **Adotar modelo estritamente linear (`Ridge`) como solução final:** Descartado porque a relação entre irradiância, temperatura da célula e eficiência do inversor é não linear; o `Ridge` apresentou MAE de teste `79,7%` maior que o `Random Forest` (`0,1621 kW` vs `0,0902 kW`) e não atingiu significância no pós-teste de Nemenyi ($p = 0,6111$).
- **Usar previsão pontual sem margem de confiança de 95% para ligar a motobomba:** Descartado porque oscilações rápidas de nuvens derrubariam a tensão CC abaixo do corte do inversor *off-grid*, causando partidas e paradas frequentes prejudiciais ao motor trifásico de 2 cv.

## 6. Riscos residuais

- **Proxy regional para geração local:** A série histórica foi construída combinando irradiância pontual da NASA POWER (`-8.807, -39.825`) com o fator de capacidade agregado das usinas fotovoltaicas de Pernambuco (ONS), o que suaviza microvariações locais de nuvens convectivas sobre o lote de 1 ha.
- **Rendimento elétrico real da motobomba e corrente de partida:** O limiar de `1,47 kW` corresponde à potência mecânica nominal de 2 cv; na operação em campo, perdas no inversor/motor e o pico de partida exigem validação com alicate amperímetro ou banco de capacitores/soft-starter.
- **Horizonte de coleta limitado a 2 anos (2024–2025):** Eventos climáticos interanuais mais extremos (El Niño / La Niña intensos) podem alterar o regime de nebulosidade no Vale do São Francisco, exigindo retreinamento periódico com dados locais do inversor.