# Correções metodológicas por entrega

As branches são entregas independentes. Nenhum merge entre elas foi realizado. As implementações de preparação e modelagem necessárias foram copiadas explicitamente para as entregas posteriores, com dados agregados e evidências rastreáveis; a E3 não recebeu resultados de classificadores ou testes E5.

| Entrega | Correção e parâmetro do professor |
| --- | --- |
| E1 | Mantido o planejamento inicial com riscos e contingências, sem inserir resultados futuros. |
| E2 | Ativada a contingência 4: ausência de snapshot impede alegação de atributos conhecidos antes da internação. Pergunta e decisão passam a avaliação retrospectiva e proposta de validação prospectiva. |
| E3 | Executada a sensibilidade prometida à coincidência canônica: 56 excessos negativos retirados; mesmos 116 positivos; grupos preservados nos 50 folds; imputação ajustada no treino e medianas estáveis. |
| E4 | Executadas 200 avaliações reais adicionais com baseline e três famílias, transformações nos treinos e busca aninhada. A comparação original e seu log não foram reescritos. |
| E5 | Repetidos testes, efeitos e ICs nos dois cenários. Friedman e Wilcoxon–Holm seguem o roteiro como exploratórios; t corrigido–Holm e ICs aproximados tratam sobreposição de treino. Nenhum cenário foi escolhido por significância. |

Parâmetros de referência: `docs/definicao-projeto.md`, seções 2.4 e 2.5; `docs/requisitos-entrega.md`, E1–E5; e `docs/templates/tabela-teste-estatistico.md`, todos da raiz. Mantidos folds idênticos entre modelos, CV 5 × 10, métrica AP, tamanho de efeito, IC e correção múltipla. As limitações e os usos inadequados permanecem documentados, conforme a rubrica.

## Conclusão da sensibilidade

A maior alteração absoluta de AP média foi 0,000017179, na árvore. No par árvore–logística, p corrigido–Holm passou de 0,485133 para 0,469139; o IC simultâneo ainda contém zero. Não foi demonstrada superioridade, equivalência ou utilidade clínica. Os resultados completos estão em `reports/estatistica-e5.json`, `reports/estatistica-e5-deduplicacao.json` e nas tabelas correspondentes.

## Limites que o arquivo público não permite eliminar

Não existe chave individual nem histórico de versões de cada ficha. Deduplicar coincidências não identifica todas as pessoas; retirar atributos posteriores óbvios não comprova disponibilidade histórica dos demais. O projeto foi reformulado para não depender dessas duas promessas. As datas ordenam o desfecho na coorte, mas não certificam previsão em tempo real. A dependência dos folds permanece parte do desenho recomendado, com análise corrigida aproximada e interpretação restrita; não foi declarada resolvida por um p-valor.

Dados brutos, processados e checkpoints individuais ficam fora do Git. A avaliação do desempenho no teste temporal continua reservada. Os scripts do professor não foram alterados. Docker e artigo continuam nas entregas correspondentes, sem alegação de validação antecipada.

Uso de IA: Codex apoiou implementação, execução das sensibilidades e documentação; verificação por logs reais, testes, conferência das tabelas e validadores oficiais. Matrícula, papéis e autoria real dos integrantes continuam sob responsabilidade da equipe; nenhum dado de participação foi inventado.

Verificação final da E5: 12 testes estatísticos, três de sensibilidade, nove de modelagem e oito de preparação aprovados (32 no total). Validadores E1–E5 aprovados. A retomada reutilizou os 200 checkpoints e preservou o log separado.
