# Três casos analisados (score do campeão; limiar c = 0,721)

| caso | cell_id | ano | municipio | alvo | score | pct_veg_nativa_t2 | focos_t1 | focos_5km_t1 | chuva_t1_mm | dist_via_principal_km | desmat_acum_t1 | alvo_t1 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Falso positivo (maior score sem desmatamento) | E0314_N8979 | 2023 | Petrolina | 0 | 0,956 | 81,66 | 0,00 | 6,00 | 517,29 | 6,38 | 0,11 | 1,00 |
| Falso negativo (menor score com desmatamento) | E0306_N8932 | 2023 | Juazeiro | 1 | 0,027 | 0,00 | 0,00 | 0,00 | 554,01 | 14,63 | 0,00 | 0,00 |
| Limítrofe (score mais próximo de c) | E0313_N9010 | 2024 | Petrolina | 0 | 0,721 | 58,41 | 0,00 | 0,00 | 557,86 | 3,10 | 0,54 | 0,00 |
| Mediana no treino: células que desmataram |  |  |  |  |  | 44,72 | 0,00 | 0,00 | 377,64 | 3,16 | 0,35 | 0,00 |
| Mediana no treino: células que não desmataram |  |  |  |  |  | 54,56 | 0,00 | 0,00 | 366,82 | 5,90 | 0,06 | 0,00 |
