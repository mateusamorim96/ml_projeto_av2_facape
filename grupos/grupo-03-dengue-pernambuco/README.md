# G03 — Triagem de risco de hospitalização por dengue em Pernambuco

Projeto AV2 de Machine Learning · FACAPE 2026.2 · **Entrega atual: E1 — Proposta**.

## Integrantes

| Nome | Matrícula | Papel |
| --- | --- | --- |
| Victor Brito | 25982 | Distribuição de responsabilidades a definir pela equipe |
| Henrique Lima | 25796 | Distribuição de responsabilidades a definir pela equipe |
| Ian Gabriel | Ainda não informada | Distribuição de responsabilidades a definir pela equipe |

Todos os integrantes deverão compreender e defender todas as etapas do trabalho.

## ODS, meta e problema

**ODS 3 — Saúde e Bem-Estar; meta 3.3 — combate às epidemias e doenças transmissíveis.** O projeto investigará a identificação de notificações de dengue com maior risco de hospitalização subsequente entre residentes em Pernambuco. O recorte abrange o estado inteiro.

A proposta completa, com justificativa local, pergunta falsificável, métricas, riscos e contingências, está em [docs/proposta.md](docs/proposta.md).

## Decisão

> “Se o modelo indicar risco de hospitalização acima de um limiar previamente definido na validação, a equipe de saúde poderá priorizar o caso para avaliação clínica e acompanhamento, conforme os protocolos vigentes.”

Falsos positivos podem aumentar a carga de acompanhamento; falsos negativos podem deixar de sinalizar casos posteriormente hospitalizados. O limiar será selecionado no desenvolvimento, antes do teste. Não há limiar clínico validado nem autorização de uso assistencial.

## Dados e licença

Fonte prevista: [Ministério da Saúde — SINAN/Dengue](https://dadosabertos.saude.gov.br/dataset/arboviroses-dengue), filtrada por UF de residência Pernambuco. Planeja-se auditar bases consolidadas de 2022–2024; volume, hospitalizações, datas, atributos e compatibilidade entre anos serão medidos na E2.

Alvo proposto: hospitalização registrada no episódio, usando apenas informação sustentada como disponível antes do evento. Internações sem ordenação temporal demonstrável não integrarão a coorte prospectiva. Valores ignorados do alvo não serão convertidos em ausência de hospitalização.

Os termos específicos do recurso ainda serão verificados. O aviso geral de licença do portal não comprova automaticamente a licença de cada arquivo. Brutos, processados e microdados não serão publicados no Git.

## Como reproduzir a verificação da E1

Na raiz do repositório, com Python 3.10 ou superior:

```sh
python -B scripts/check_entrega.py --grupo grupo-03 --entrega E1
python -B scripts/check_entrega.py --namespace
```

O esqueleto foi gerado pelo script oficial. Pipeline, dependências, configuração, artigo e Docker herdados do template são pontos de partida para as próximas etapas; não representam implementação ou reprodução de resultados. Não é necessário instalar dependências de ML para revisar a proposta.

## Resultados e métricas planejadas

Ainda não existem resultados experimentais. A métrica principal será **Average Precision (AP)**, resumo da curva precisão–recall, distinguida da área trapezoidal. Recall, precisão, F2 e carga de alertas serão avaliados no limiar congelado. A hipótese é superar referências constante e linear com ganho sustentado e utilidade prática.

## Limitações e uso responsável

Hospitalização registrada depende também de acesso ao serviço, práticas assistenciais e completude da notificação. A ficha consolidada não garante que todos os campos existissem na avaliação inicial. A viabilidade temporal do problema será auditada antes da modelagem.

O estudo será retrospectivo e acadêmico. Não usar para diagnóstico, prescrição, indicação automática de internação ou recusa de atendimento. Avaliar diferenças por subgrupo sem expor pessoas ou pequenos grupos identificáveis. Não alegar redução de óbitos, internações ou transmissão sem evidência própria.

## Estrutura e próximas entregas

- `docs/proposta.md`: proposta E1.
- `docs/dicionario-de-dados.md`: roteiro para auditoria E2.
- `docs/decisoes-tecnicas.md`: roteiro para decisões das etapas seguintes.
- `configs/`, `src/`, `notebooks/`, `experiments/`, `reports/`: esqueleto para E3–E6.
- `article/` e `slides/`: comunicação prevista para E7.

## Uso de IA

Codex auxiliou na elaboração da proposta e na consulta a fontes oficiais. Verificação nesta etapa: leitura das regras e do template do professor, conferência documental e validação estrutural E1. A equipe é responsável por revisar o conteúdo e realizar a defesa.
