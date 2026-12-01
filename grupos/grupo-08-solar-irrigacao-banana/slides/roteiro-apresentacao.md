# Roteiro de Apresentação e Divisão de Fala — Grupo G08

- **Arquivo de slides:** `slides/apresentacao-g08.tex` (compilável via `latexmk -pdf apresentacao-g08.tex`)
- **Tempo total sugerido:** 10 a 12 minutos

## Divisão entre os 4 integrantes

1. **André Medrado Freire (Slides 1 e 2 — ~3 min):**
   - Contextualização do Vale do São Francisco, alinhamento com ODS 7 (meta 7.2) e ODS 2 (meta 2.4).
   - Regra de decisão operacional da motobomba de 2 cv (`1,47 kW` com margem inferior de 95%) e integração NASA POWER + ONS sem vazamento de dados.
2. **Lázaro Emanoel da Silva de Souza (Slide 3 — ~2,5 min):**
   - Split temporal estrito (80% treino / 20% teste), engenharia das 20 variáveis causais e validação cruzada expansiva (`TimeSeriesSplit` 5 folds) com `Pipeline` fechado.
3. **Juan Glauber Oliveira Porto (Slides 4 e 5 — ~3 min):**
   - Comparação das 4 abordagens, teste global de Friedman ($\chi^2 = 13,5600, p = 0,0036$) e pós-teste de Nemenyi ($p = 0,0079$ para o `Random Forest`, redução de 56,3% no MAE).
   - Ganho prático na irrigação: salto de `286` horas para `775` horas seguras de bombeamento (`98,06%` de precisão operacional).
4. **Alessandro Galvão do Nascimento Filho (Slides 6 e 7 — ~2,5 min):**
   - Análise estratificada de erros (diferença entre MAE global de `0,0902 kW` e janela diurna de `0,1712 kW`), importância por permutação, reprodutibilidade via Docker (`@sha256`) e limitações/trabalhos futuros em campo.