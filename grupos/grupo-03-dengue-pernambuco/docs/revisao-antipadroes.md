# Revisão de anti-padrões — G03

Revisão de 02/12/2026. Escopo: pasta do grupo nas branches E1, E2, E3, E4 e E5, contra a seção Anti-padrões de `docs/requisitos-entrega.md` da raiz. Não foram alterados arquivos do professor. A revisão combina leitura de código com execução; aprovação estrutural não equivale a validação científica.

## Revisão por branch

| Branch | Resultado dentro do escopo da entrega |
| --- | --- |
| `grupo-03/entrega-e1` | Proposta específica, AP justificada, decisão condicional e sem promessa de impacto. A revisão inicial não identificou anti-padrão direto; ver a atualização metodológica abaixo. |
| `grupo-03/entrega-e2` | Dados oficiais, licença e hashes; tabelas regeneradas coincidem com as publicadas. A revisão inicial não identificou anti-padrão direto; ver a atualização metodológica abaixo. |
| `grupo-03/entrega-e3` | Split antes do ajuste, notebook executado com cinco gráficos e sem erros; imputação no treino. A revisão inicial não identificou anti-padrão direto; ver a atualização metodológica abaixo. |
| `grupo-03/entrega-e4` | Baseline e três famílias, seleção interna por AP, teste isolado e comparação explicitamente preliminar. As 200 métricas conferem com runs.csv. Não há escolha de modelo operacional. A revisão inicial não identificou anti-padrão direto; ver a atualização metodológica abaixo. |
| `grupo-03/entrega-e5` | Corrigidos orquestração incompatível com E5, destaque indevido de testes que ignoram a dependência, ausência de escala de cores e verificações insuficientes de integridade da tabela de entrada. |

As correções foram feitas na E5, onde os problemas foram introduzidos. As E1–E4 não receberam mudanças artificiais. O snapshot anterior à correção de cada branch, incluindo hash do commit revisado, está em `reports/revisao-branches-antipadroes.json`.

## Dataset didático ou sintético

Não identificado: aquisição do SINAN/MS com recursos oficiais e SHA-256. A coorte tem 91.673 episódios elegíveis. Perturbações locais em testes de software não são dados de experimento e não entram no log científico. Leitura de `src/data/adquirir.py`, `auditar-dados.py`, `prepare.py` e configuração de fontes.

## Apenas acurácia em dados desbalanceados

Não identificado: AP principal; recall, precisão, F2 e proporção de alertas secundárias. A prevalência e a limitação do alvo são documentadas desde E1/E2. O código de modelagem calcula AP, sem seleção por acurácia.

## Escolher o melhor pela terceira casa decimal

A E4 ordena médias descritivamente e registra `statistical_superiority_claimed=false`, sem ajuste final. O campo histórico `champion_by_mean_cv_only` é um rótulo descritivo qualificado, não um modelo selecionado. Na E5, a saída passa a declarar `model_selected=false`. A análise principal agora é t pareado corrigido + Holm, com efeitos e ICs simultâneos aproximados; Friedman/Wilcoxon são apenas exploratórios. A diferença árvore–logística não sustenta superioridade, equivalência ou uso clínico. Dependência dos folds e aproximação estatística continuam limitações do desenho; não foram alegadamente eliminadas.

## Ajuste olhando o teste

Não identificado: `load_development` abre apenas desenvolvimento e confere hashes/manifestos; seleção usa três folds internos. `evaluate_one` prepara os treinos e escolhe hiperparâmetros antes de calcular a AP externa. Teste de software bloqueia abertura do holdout no carregador de modelagem e perturba rótulos externos sem alterar a escolha interna. Teste temporal permanece sem métricas de desempenho.

## Notebook irreprodutível

Nas E3–E5: sete células de código executadas, cinco saídas PNG e nenhum erro. O executor usa kernel real, confere saídas e registra hash. A reprodução da preparação e do pipeline completo foi exercitada na revisão. Corrigida na E5 a incompatibilidade que fazia `run_modeling` rejeitar o escopo E5: a orquestração reutiliza o contrato científico E4, sem alterar grades, fontes de modelagem ou assinatura dos checkpoints.

## Tabela manual divergente do código

As três tabelas E2 foram regeneradas isoladamente nos snapshots E2–E5 e comparadas como registros CSV: coincidência. As 200 métricas E4/E5 foram comparadas com o log científico: coincidência. As tabelas E5 são geradas por script. Acrescentada validação executável entre AP/parametrização de cada tarefa e runs.csv, identidade da rodada e contagens das matrizes; alterações manuais incompatíveis agora falham. Os resumos narrativos arredondados permanecem interpretações documentais, não substituem os CSVs.

## README genérico ou comando não executável

READMEs E1/E2 contêm comandos próprios das entregas e marcam ML/Docker como futuros. E3/E4 têm reprodução e limites específicos. Corrigido o comando completo E5, verificado até o fim em diretório externo com dados e checkpoints existentes. Preparação, 200 avaliações retomadas e estatística concluíram; retomada não é treinamento independente. O log científico original não foi reescrito.

## Docker que não constrói

Docker é requisito da E6, ainda sem branch de entrega. Os READMEs declaram expressamente a ausência de validação de Docker. Não há `latest` nem caminho absoluto no Dockerfile do grupo; há tag `python:3.11-slim`, dependências fixadas e CMD. O aviso sobre digest permanece. Build/run em ambiente limpo não foi demonstrado nesta revisão e deve ser validado na E6; não foi declarado corrigido ou aprovado por inferência.

## Artigo sem números ou gráficos sem unidade/legenda

O artigo ainda é o esqueleto explicitamente reservado à E7; não existe branch E7. A ausência de resultados no artigo não foi apresentada como entrega final. Os cinco gráficos EDA têm eixos e unidades. Na E5, adicionada barra com escala 0–1 às cores das matrizes; contagens são médias por fold, com limiar 0,5, sem somar repetições como pacientes diferentes. Barras de AP são desvio, e o gráfico de diferenças identifica ICs simultâneos aproximados.

## Promessa de impacto sem evidência

Não identificada: proposta e README excluem alegação de redução de hospitalizações, mortalidade ou transmissão; não autorizam diagnóstico, recusa de atendimento ou implantação clínica. Resultado negativo/inconclusivo preservado.

## Dados pessoais em data/raw versionado

Nenhuma branch E1–E5 contém brutos versionados: apenas `.gitkeep`. Nenhum arquivo acima de 20 MB. Dados processados, índices e escores individuais permanecem no cache externo. Os relatórios conferidos são agregados. Isso não equivale a uma certificação formal de anonimização.

## Histórico com apenas update no último dia

Não identificado esse padrão: há diversos commits com mensagens `[G03] tipo: descrição` separados por implementação, teste e documentação. O histórico disponível foi produzido em poucos dias e não demonstra as quatro semanas nem autoria de todos, requisitos da E6. Datas/autoria não foram fabricadas nem histórico reescrito; participação real da equipe segue pendente.

## Verificações executadas

- Validador oficial de cada snapshot E1–E5: aprovado; aviso de digest permanece.
- Regeneração e comparação das tabelas E2 em cada snapshot aplicável.
- Conferência das 200 APs de treino/validação contra o log E4/E5.
- Inspeção do notebook e leitura de separação temporal, atributos, CV, seleção e checkpoints.
- Pipeline completo E5 com cache oficial e saída isolada: chegou à estatística após as 200 tarefas retomadas; evidência em `reports/revisao-pipeline-e5.txt`.
- Dez testes estatísticos, nove de modelagem e oito de preparação.

Uso de IA: Codex apoiou revisão, correções e verificações. As conclusões acima se limitam ao código e aos artefatos disponíveis, sem certificação de ausência de defeitos ou de utilidade clínica.


## Atualização metodológica após revisão dos compromissos da proposta

A revisão inicial acima e seu JSON são históricos; não certificam ausência de riscos. A verificação posterior encontrou uma sensibilidade à deduplicação prevista na E2 e ainda não executada, além de uma disponibilidade temporal insuficiente para sustentar a formulação de triagem. Foram corrigidas de forma independente nas branches correspondentes, sem merge: E2 reformula a pergunta/decisão; E3 quantifica a preparação com representantes canônicos; E4 refaz 200 avaliações aninhadas; E5 compara os dois cenários com os mesmos métodos, efeitos e ICs. As implementações necessárias foram incluídas em cada entrega posterior sem importar resultados futuros para entregas anteriores. As evidências e os limites encontram-se no README e em decisoes-tecnicas.md.
