# Proposta do Projeto — G03
Entrega E1 · Triagem de risco de hospitalização por dengue em Pernambuco

## 1. ODS e meta

- **ODS:** 3 — Saúde e Bem-Estar.
- **Meta:** 3.3 — Até 2030, acabar com as epidemias de AIDS, tuberculose, malária e doenças tropicais negligenciadas e combater a hepatite, as doenças transmitidas pela água e outras doenças transmissíveis [1].
- **Por que essa meta:** o projeto investiga apoio à identificação de notificações com maior risco de hospitalização por dengue. A contribuição pretendida é qualificar a priorização para avaliação e acompanhamento. Melhor desempenho preditivo não comprova redução de hospitalizações, mortalidade ou transmissão; esses impactos exigiriam avaliação posterior.
- **Relevância local:** o recorte abrange o estado de Pernambuco, sem restrição a Petrolina ou ao semiárido. A SES-PE descreve a recorrência de epidemias e a necessidade de organizar a rede para a sazonalidade das arboviroses [2]. Essa demanda fundamenta o estudo estadual, incluindo diferenças entre municípios e regiões de saúde.

## 2. Problema

Casos notificados de dengue podem apresentar trajetórias diferentes, e a hospitalização é um desfecho registrado na investigação epidemiológica. O projeto pretende estudar se características disponíveis no momento inicial de notificação ajudam a ordenar os casos por risco de hospitalização subsequente.

O público beneficiário são pessoas notificadas residentes em Pernambuco e equipes responsáveis pela avaliação e pelo acompanhamento. O estudo é retrospectivo: as bases do SINAN reúnem notificação e investigação, com possibilidade de atualização após o atendimento [3,4]. Não se presume acesso em tempo real nem integração com unidades de saúde.

A referência assistencial permanece a avaliação profissional conforme os protocolos vigentes. Não foi observado nem medido o fluxo atual de uma unidade específica; portanto, não se afirma que exista uma fila manual ou uma falha operacional comprovada. A oportunidade de pesquisa é avaliar informação histórica institucional, com um baseline explícito, antes de propor qualquer aplicação.

**Escopo:** classificação binária de hospitalização registrada no episódio notificado, com residência em Pernambuco. Ficam fora diagnóstico de dengue, previsão de surtos, determinação de necessidade clínica de leito, prescrição, despacho de ambulância e implantação com usuários reais. Hospitalização também depende do acesso e das práticas dos serviços; não é sinônimo de gravidade biológica.

## 3. Pergunta de ML

Entre as notificações de dengue de residentes em Pernambuco elegíveis para avaliação anterior à internação, modelos com atributos disponíveis na notificação inicial conseguem discriminar hospitalização subsequente no episódio melhor que um baseline sem informação individual e uma regressão logística, segundo Average Precision em dados reservados?

A hipótese de ganho será refutada se não houver melhoria sustentada sobre essas referências, considerando incerteza e utilidade no limiar escolhido. Não se escolherá uma nova métrica para favorecer resultados observados.

## 4. Decisão

> “Se o modelo indicar risco de hospitalização acima de um limiar previamente definido na validação, a equipe de saúde poderá priorizar o caso para avaliação clínica e acompanhamento, conforme os protocolos vigentes.”

- **Quem decide:** equipe assistencial responsável pela avaliação e pelo acompanhamento, mantendo a decisão clínica com profissionais habilitados.
- **Quando decide:** no momento de avaliação inicial representado pela notificação, antes de uma eventual internação. A proposta não fixa um prazo de espera clínica nem substitui regras de atendimento urgente.
- **Limiar:** selecionado exclusivamente no desenvolvimento, por análise de recall, precisão e carga de alertas. Critérios e regra serão congelados antes do teste. Não há limiar clinicamente validado nesta entrega.
- **Falso positivo:** priorizar um caso que não apresenta hospitalização registrada pode consumir tempo e capacidade de acompanhamento. Não significa que a avaliação tenha sido clinicamente desnecessária.
- **Falso negativo:** deixar de sinalizar um caso que será hospitalizado pode reduzir a oportunidade de acompanhamento prioritário. A ausência de alerta nunca autoriza negar atendimento.
- **Sem o modelo:** mantém-se a avaliação assistencial usual. A comparação experimental usa referência constante baseada na prevalência do treino e regressão logística; não representa um ensaio contra profissionais.

## 5. Formulação técnica

- **Aprendizado:** supervisionado, classificação binária.
- **Unidade:** episódio de notificação, não município nem pessoa identificada. Duplicatas e possíveis notificações repetidas serão auditadas para evitar contaminação entre partições.
- **População:** notificações de dengue de residentes em Pernambuco, segundo código oficial de UF de residência. A inclusão não dependerá da classificação final da doença, informação posterior à notificação. As regras de elegibilidade e o período serão documentados antes da modelagem.
- **Alvo:** 1 para hospitalização informada como “sim”; 0 para “não”, conforme o dicionário da versão selecionada. Branco, ignorado ou código inválido não viram 0. O mapeamento será confirmado na E2. Para o positivo representar um evento futuro, a data de internação deverá ser posterior à data de notificação. Internações anteriores, no mesmo dia sem horário suficiente para ordenar eventos, ou com data ausente/inconsistente serão excluídas da coorte prospectiva e quantificadas. Isso restringe a generalização e será discutido.
- **Horizonte:** hospitalização subsequente registrada no mesmo episódio até seu encerramento. Não se promete prever em 24 horas ou sete dias sem acompanhamento que sustente esse horizonte. Usar base anual consolidada e auditar maturidade dos registros, encerramento e censura antes de definir a coorte final.
- **Atributos candidatos:** idade ou faixa etária, sexo, informações de calendário e características clínicas prévias cuja disponibilidade no momento de previsão possa ser sustentada. Sintomas e comorbidades não serão admitidos automaticamente por constarem na ficha consolidada. Se não houver comprovação temporal suficiente, serão excluídos da análise principal.
- **Exclusões:** alvo, data/local de internação, evolução, óbito, classificação final, encerramento, exames posteriores e manifestações de gravidade registradas após a origem de previsão; identificadores individuais e endereços detalhados. Datas posteriores poderão ser usadas somente para construir/auditar o desfecho, nunca como preditores.
- **Métrica principal:** Average Precision (AP), resumo da curva precisão–recall calculado por `average_precision_score` [5]. Embora frequentemente chamada PR-AUC, AP não é a integração trapezoidal da curva; a implementação e o nome serão explícitos. É adequada ao foco na classe hospitalizada, cujo desbalanceamento será medido na E2. O valor será interpretado junto à prevalência e aos baselines.
- **Secundárias:** recall, precisão, F2, matriz de confusão e proporção de alertas no limiar congelado; avaliação de calibração se os escores forem apresentados como probabilidades. Acurácia não será critério principal, pois pode ocultar falhas na classe menos frequente.

**Plano de avaliação:** separar o teste antes de ajustar transformações, selecionar atributos ou hiperparâmetros. Reservar preferencialmente o período mais recente elegível para uma avaliação temporal externa. No desenvolvimento, empregar folds compartilhados entre modelos, transformações dentro de Pipeline e ajuste aninhado. O protocolo de CV repetida exigido pelo curso será especificado após auditar anos, eventos e duplicatas, distinguindo comparação interna de generalização temporal. Comparar baseline constante e famílias linear, árvore/ensemble e outra família distinta, a definir na E4. Reportar média, dispersão, efeito, IC e comparação pareada adequada na E5. Nenhum treinamento ocorre na E1.

## 6. Dados previstos

- **Fonte:** Ministério da Saúde, SINAN/Dengue, Portal de Dados Abertos do SUS [3], com documentação oficial [4].
- **Recorte planejado:** residentes em Pernambuco; começar pela disponibilidade de bases anuais consolidadas de 2022–2024. Os anos são uma intenção de aquisição, não uma auditoria já concluída. Mudanças de esquema deverão ser verificadas antes de unir arquivos.
- **Volume esperado:** buscar pelo menos 5.000 episódios elegíveis e atributos suficientes para satisfazer o critério não-toy. O total bruto, o total após filtros, a quantidade de hospitalizações, a prevalência e o número de atributos ainda não foram medidos. Não se presume que notificações brutas atendam ao critério após as exclusões.
- **Licença:** o portal consultado apresenta aviso de CC Atribuição-SemDerivações 3.0 para o conteúdo do site. Esse aviso não será tratado automaticamente como licença específica de todos os recursos de dados. A E2 verificará os termos aplicáveis ao arquivo escolhido, a permissão de análise acadêmica e a documentação de atribuição antes de declarar conformidade. Brutos não serão redistribuídos.
- **Auditoria prevista:** URL exata, data de download, versão, dicionário, SHA-256, critérios de inclusão, códigos do alvo, perdas por filtro, nulos e consistência de datas.
- **Privacidade:** utilizar apenas a disseminação pública desidentificada; não tentar reidentificar, não buscar nomes/endereços, não publicar registros individuais. Avaliar combinações de quase identificadores, agregar relatórios e evitar células pequenas identificáveis. Brutos e processados ficam fora do Git.
- **Plano B:** manter dengue e Pernambuco, ampliando anos consolidados compatíveis ou utilizando a disseminação oficial alternativa do DATASUS. Se a hospitalização futura não puder ser sustentada, interromper essa formulação e discutir com o grupo uma análise retrospectiva de hospitalização registrada, identificando a mudança de objetivo. Não ampliar silenciosamente o território nem fabricar dados.

## 7. Riscos e plano de contingência

Probabilidades abaixo são avaliações qualitativas iniciais, não frequências medidas.

| Risco | Probabilidade inicial | Impacto | Mitigação |
| --- | --- | --- | --- |
| Indisponibilidade de download ou mudança de esquema | Média | Alto | Usar recursos oficiais alternativos, preservar hashes e comparar dicionários anuais |
| Alvo ausente ou datas que não permitem ordenar eventos | Média | Crítico | Quantificar perdas e suspender a promessa de previsão futura se a coorte não puder ser construída |
| Poucas hospitalizações elegíveis | Média | Alto | Ampliar anos compatíveis dentro de Pernambuco e reduzir folds; não gerar casos sintéticos para substituir a base real |
| Informação clínica atualizada depois da internação | Alta | Crítico | Lista explícita de atributos admissíveis e auditoria temporal; excluir campos sem sustentação |
| Viés de acesso aos serviços e subnotificação | Alta | Alto | Explicitar que o alvo mede hospitalização registrada e analisar erros por subgrupo |
| Mudança entre anos, regiões ou práticas de notificação | Alta | Alto | Teste temporal reservado, análise por ano/região e limites de generalização |
| Reidentificação em combinações de dados | Média | Alto | Minimização, relatórios agregados e nenhuma publicação de microdados |
| Escores interpretados como diagnóstico ou autorização para negar cuidado | Média | Crítico | Uso acadêmico, interpretação humana e declaração de usos inadequados |
| Termos de uso não comprovados | Média | Alto | Verificar licença do recurso na E2 antes de prosseguir com uso ou distribuição incompatíveis |

Analisar desempenho por faixa etária, sexo e região de saúde, quando disponíveis e com eventos suficientes. Outras dimensões de equidade, como raça/cor, dependem de qualidade e avaliação ética; o uso para auditoria não implica inclusão automática como preditor. Não interpretar baixa hospitalização em um subgrupo como menor necessidade de cuidado.

## 8. O que faria o grupo mudar de rumo

1. Se a licença ou os termos não sustentarem o uso previsto, suspender o recurso e procurar uma alternativa oficial compatível.
2. Se a coorte estadual não atender ao critério não-toy após os filtros, ampliar os anos compatíveis; persistindo a insuficiência, revisar a pergunta antes da E3.
3. Se faltarem eventos para que todas as partições contenham ambas as classes, reduzir a complexidade do protocolo e/ou ampliar o período; não calcular AP ou recall como se uma partição sem positivos fosse adequada.
4. Se as datas e a proveniência dos atributos não sustentarem uma origem anterior à internação, abandonar a alegação de triagem prospectiva e registrar uma reformulação explícita antes de treinar.
5. Se mudanças de esquema impedirem compatibilidade entre anos, restringir o período e reavaliar volume, alvo e divisão.
6. Se os modelos não apresentarem ganho sustentado ou gerarem alertas excessivos, reportar o resultado negativo e não recomendar uso operacional.

## Responsabilidade e situação da E1

Integrantes: Victor Brito (25982), Henrique Lima (25796) e Ian Gabriel (matrícula ainda não informada). A distribuição individual de papéis será definida pela equipe; todos deverão compreender dados, código, resultados e limitações.

A E1 entrega formulação e planejamento. Aquisição e licença do recurso serão auditadas na E2; EDA, treinamento, estatística e Docker pertencem às entregas seguintes. Uso de IA: Codex auxiliou a redação e a consulta às fontes; foram conferidos os critérios E1 e a documentação oficial. A revisão e a defesa do conteúdo permanecem com os integrantes.

## Referências

Fontes consultadas em 01/12/2026.

1. [ONU — ODS 3 e meta 3.3](https://sdgs.un.org/goals/goal3).
2. [SES-PE — Plano de Enfrentamento das Arboviroses 2025/2026](https://portal.saude.pe.gov.br/pernambuco-divulga-plano-de-enfrentamento-das-arboviroses-2025-2026/).
3. [Ministério da Saúde — Dados abertos SINAN/Dengue](https://dadosabertos.saude.gov.br/dataset/arboviroses-dengue).
4. [SINAN — Instruções de preenchimento da ficha dengue/chikungunya](https://portalsinan.saude.gov.br/images/documentos/Agravos/Dengue/Instrucional_DENGUE_CHIK.pdf).
5. [Scikit-learn — Average Precision](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.average_precision_score.html).

## Atualização de viabilidade na E2

A auditoria de 01/12/2026 ampliou o período de 2022–2024 para 2019–2024, mantendo a residência em Pernambuco, conforme a contingência desta proposta. Foram encontrados 208.397 registros estaduais, dos quais 91.673 atendem às regras temporais e de completude, com 153 hospitalizações posteriores à notificação. Os 54 positivos de 2022–2024 motivaram a ampliação.

A licença específica do conjunto foi identificada como Creative Commons Atribuição (cc-by) nos metadados estruturados do catálogo. Os brutos permanecem fora do Git.

Para a análise principal, os campos clínicos da investigação foram excluídos por ausência de histórico de preenchimento. Os atributos previstos passam a ser idade convertida, sexo, situação gestacional, mês e dias desde primeiros sintomas. A formulação continua retrospectiva, sob hipótese de disponibilidade desses dados gerais na origem; não há comprovação de triagem em tempo real.

Hospitalizações anteriores ou no mesmo dia da notificação não foram convertidas em exemplos de evento futuro. A seleção retém somente 153 das 6.240 hospitalizações registradas; o estudo não representará todas as internações por dengue do estado. As contagens não são métricas de um modelo.

Regras, hashes, compatibilidade, ausência do alvo, duplicatas aparentes e riscos de privacidade estão documentados em [dicionario-de-dados.md](dicionario-de-dados.md). Esta atualização complementa o planejamento E1 acima e registra as decisões da E2, sem alterar retrospectivamente a branch já submetida da E1.

## Atualização de preparação na E3

Foram congelados desenvolvimento anterior a 2024, com desfechos encerrados antes desse corte, e teste temporal a partir de 01/01/2024. A E3 entrega preparação executável por YAML, cinco visualizações com conclusões e notebook executado, sem treinar classificadores ou calcular desempenho no teste.

O desenvolvimento tem 82.609 registros e 116 positivos. A baixa prevalência reforça a escolha de Average Precision, recall e precisão. As decisões sobre dados ausentes, datas implausíveis e grupos canônicos estão em [decisoes-tecnicas.md](decisoes-tecnicas.md).

## Atualização de modelagem na E4

A E4 comparou baseline e três famílias em 50 folds externos compartilhados, com busca aninhada de três folds internos. Foram registradas 200 avaliações no desenvolvimento. A comparação é preliminar: não há alegação de superioridade estatística, limiar clínico ou desempenho no teste de 2024. Protocolo e resultados estão no README e em [protocolo-modelagem.md](protocolo-modelagem.md).
