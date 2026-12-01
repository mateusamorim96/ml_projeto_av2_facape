# G08 - Previsão de Geração Solar para Irrigação de Banana Pacovan no Vale do São Francisco

> Projeto AV2 de Machine Learning · FACAPE 2026.2
> Pasta: `grupos/grupo-08-solar-irrigacao-banana` · Entrega atual: E3

## Integrantes

| Nome | Matrícula | Papel |
| ---- | --------- | ----- |
| André Medrado Freire | 26726 | dados e pipeline |
| Lázaro Emanoel da Silva de Souza | 25490 | modelagem |
| Juan Glauber Oliveira Porto | 25128 | avaliação e estatística |
| Alessandro Galvão do Nascimento Filho | 25786 | artigo, Docker e apresentação |

---

## 1. ODS, meta e problema

- **ODS:** ODS 7 - Energia Limpa e Acessível (com relação direta com a ODS 2 - Fome Zero e Agricultura Sustentável)
- **Meta:** 7.2 - Aumentar a participação de energias renováveis na matriz energética até 2030 (relacionada à Meta 2.4 de produção agrícola sustentável)
- **Problema:** Em áreas irrigadas do Vale do São Francisco (com referência em Petrolina e Santa Maria da Boa Vista - PE) que usam energia solar *off-grid* sem baterias, a bomba d'água depende direto da potência que os painéis geram naquele horário. No sistema usado como base (1 ha de banana Pacovan, gotejamento de 5.000 L/h, motobomba trifásica de 2 cv em 220/380 V, 8 placas de 550 W somando 4,4 kWp e inversor de 4,4 kW), o produtor liga a irrigação olhando o tempo na hora. Quando entram nuvens e a potência cai de repente, o inversor pode desarmar e interromper a rega.
- **Público/beneficiário:** Produtores rurais e operadores responsáveis pelo manejo de irrigação no Vale do São Francisco.

## 2. Decisão

> “Se o modelo prever potência solar acima do consumo elétrico mínimo da motobomba (estimado inicialmente a partir dos 1,47 kW mecânicos do motor de 2 cv ajustados pelo rendimento, valor que será confirmado na medição de campo) e o intervalo de confiança de 95% também ficar acima desse limite, o operador acionará o setor de gotejamento no turno seguinte, em até 1 hora.”

- **Custo do falso positivo:** Ligar a bomba sem baterias quando a geração real não aguenta a carga, causando queda de tensão, desarme do inversor e parada na irrigação.
- **Custo do falso negativo:** Deixar de irrigar num horário em que havia sol e potência suficientes, perdendo janela útil de bombeamento.
- **Métrica principal:** MAE (Erro Absoluto Médio, em kW / kWh), porque mostra o erro direto na mesma unidade usada para decidir se a bomba liga ou não, sem ser tão puxado por picos isolados. Como apoio, usamos RMSE e $R^2$.

## 3. Dados e licença

- **Fonte:** NASA POWER (`https://power.larc.nasa.gov/api/temporal/hourly/point`, ponto em Santa Maria da Boa Vista/PE: `-8.807, -39.825`) cruzada com os dados horários de geração solar e capacidade instalada do ONS Dados Abertos (`https://dados.ons.org.br/dataset/geracao-usina-2` e `capacidade-geracao`, usinas fotovoltaicas de Pernambuco).
- **Data de acesso:** `2026-11-28` (registrada em `data/raw/manifest.json` pelo script `src/data/download.py`).
- **Hash SHA-256 (`data/raw/solar_vale_sf_raw.csv`):** `139054f7ef6f5aaaa098bb0d57198005c1804e5e9c639c70a999e91b6193ace2`
- **Licença:** Domínio público (NASA) e licença aberta CC-BY / Dados Abertos (ONS).
- **Volume:** 17.544 registros horários (de `2024-01-01 00:00:00` a `2025-12-31 23:00:00`) $\times$ 17 colunas entre variáveis climáticas, irradiância, marcações de tempo e geração solar.
- **Alvo:** Potência elétrica solar horária equivalente para o arranjo de 4,4 kWp (`potencia_kw` $\in [0, 4,4]\text{ kW}$, obtida a partir do fator de capacidade real $FC_t$ das usinas de PE).
- Detalhes completos da auditoria em [`docs/dicionario-de-dados.md`](docs/dicionario-de-dados.md).

## 4. Como reproduzir

```bash
# 1. ambiente local
python -m venv .venv
# Windows: .venv\Scripts\activate | Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt

# 2. coleta auditavel dos dados brutos (gera data/raw/solar_vale_sf_raw.csv e manifest.json)
python src/data/download.py

# 3. pipeline completo
python -m src.pipeline --config configs/base.yaml

# 4. ou via Docker (ambiente limpo)
docker build -t grupo-08-solar-irrigacao-banana .
docker run --rm grupo-08-solar-irrigacao-banana
```

- **Tempo estimado de execução:** Cerca de 3 a 6 minutos em CPU comum de 4 núcleos (incluindo coleta e treino do pipeline)
- **Saídas:** `reports/tables/`, `reports/figures/`, `reports/environment.json`

## 5. Resultados principais

| Modelo | Hiperparâmetros (CV interna) | Métrica MAE CV (média ± desvio) | IC 95% (CV) | Teste MAE / $R^2$ | Nemenyi $p$ vs baseline |
| ------ | ---------------------------- | ------------------------------- | ----------- | ----------------- | ----------------------- |
| Persistência (baseline) | – | `0,2261 ± 0,0405 kW` | `± 0,0355 kW` | `0,1863 kW` / `0,8558` | – |
| Ridge Regression | `alpha=10.0` | `0,1343 ± 0,0161 kW` | `± 0,0141 kW` | `0,1621 kW` / `0,9311` | `0,6111` *(Wilcoxon teste: `1,4e-05`)* |
| **Random Forest Regressor** | `n_estimators=200, max_depth=None` | **`0,0988 ± 0,0112 kW`** | **`± 0,0098 kW`** | **`0,0902 kW` / `0,9686`** | **`0,0079`** *(redução de 56,3%)* |
| HistGradientBoostingRegressor | `learning_rate=0.1, max_depth=10` | `0,1002 ± 0,0120 kW` | `± 0,0105 kW` | `0,0918 kW` / `0,9677` | `0,0173` *(redução de 55,7%)* |

- **Teste global de Friedman:** $\chi^2 = 13,5600$ ($p = 0,0036$), com Distância Crítica de Nemenyi $CD = 2,0976$ ($\alpha = 0,05$).
- **Impacto na regra operacional ($\ge 1,47\text{ kW}$ com margem de 95%):** O `Random Forest` eleva o aproveitamento das janelas úteis de `27,0%` (`286 h` no baseline) para `72,2%` (`775 h`), com `98,06%` de precisão operacional.
- **Figuras e tabelas:** Geradas automaticamente por `src/pipeline.py` em `reports/figures/` e `reports/tables/`.

## 6. Limitações

- Os dados públicos usados vêm de usinas solares de Pernambuco (ONS) e de satélite/reanálise (NASA POWER), não de um medidor instalado direto no inversor da propriedade.
- Dados específicos do equipamento local (placa completa do motor de 2 cv, modelo exato do inversor, o que o medidor registra e horários exatos da bomba) ainda estão sendo conferidos em campo.
- O modelo serve apenas como apoio ao planejamento dos turnos de rega; ele não substitui a avaliação de um eletricista ou engenheiro nem liga a bomba sozinho.

## 7. Uso responsável

- **Não usar para:** Acionar motores ou bombas automaticamente sem supervisão humana, nem calcular sozinho a necessidade de água da lavoura.
- **Dados pessoais:** Nenhum. A base reúne apenas registros climáticos e geração elétrica agregada por usina, sem dados pessoais (de acordo com a LGPD).
- **Desempenho por subgrupo:** Na E4/E5 vamos separar os erros por turno do dia (manhã e tarde) e por períodos mais secos ou mais nublados da região.
- **Uso de IA generativa:** Usamos IA para revisar a redação e organizar a estrutura inicial dos arquivos de documentação e código; cada parte foi conferida, ajustada e testada pelos integrantes do grupo.

---

## Estrutura desta pasta

```text
grupo-08-solar-irrigacao-banana/
├── README.md               ← este arquivo
├── configs/base.yaml       ← seed, caminhos, folds, hiperparâmetros
├── data/raw/               ← NÃO versionado
├── src/                    ← data, features, models, evaluation, pipeline
├── notebooks/              ← EDA e experimentos
├── experiments/runs.csv    ← log de execuções
├── reports/                ← tabelas e figuras geradas
├── article/                ← artigo IMRaD
├── slides/                 ← apresentação
└── docs/                   ← proposta, dicionário, decisões técnicas
```