# Proposta do Projeto — G06 · Motivo do abandono escolar a partir do perfil do jovem

> Entrega E1 · Projeto AV2 de Machine Learning · FACAPE 2026.2

## 1. ODS e meta

- **ODS:** 4 — Educação de qualidade.
- **Meta:** **4.1** — texto oficial da ONU: “Até 2030, garantir que todas as
  meninas e meninos completem o ensino primário e secundário livre, equitativo e de
  qualidade, que conduza a resultados de aprendizagem relevantes e eficazes”. No
  Brasil, isso corresponde à conclusão do ensino fundamental e médio.
- **Meta relacionada:** **4.5** — “Até 2030, eliminar as disparidades de gênero na
  educação e garantir a igualdade de acesso a todos os níveis de educação e formação
  profissional para os mais vulneráveis (...)”. É a base da análise por subgrupo
  (sexo, cor/raça, zona).
- **Fonte:** ONU Brasil, ODS 4 — <https://brasil.un.org/pt-br/sdgs/4>.
- **Por que essa meta:** a meta 4.1 só é atingida se os jovens que saíram da escola
  voltarem e concluírem a educação básica. Trazer alguém de volta exige saber
  **por que** ele saiu: quem saiu para trabalhar precisa de turno noturno ou EJA;
  quem saiu por gravidez ou para cuidar de alguém precisa de creche e rede de apoio;
  quem saiu por desinteresse precisa de outra abordagem pedagógica.
- **Relevância local:** o Nordeste concentra a maior proporção de jovens que deixam
  a escola por **falta de interesse** (31,5% em 2019, segundo o IBGE) e tem a menor
  taxa de conclusão da educação básica do país. Em 2025, 7,7 milhões de brasileiros
  de 14 a 29 anos não tinham concluído o ensino médio; o motivo mais citado foi a
  necessidade de trabalhar (43%). Para mulheres, trabalho (26,2%) e gravidez (24,7%)
  lideram. Petrolina e o Sertão pernambucano combinam trabalho precoce (agricultura
  irrigada, comércio) e renda baixa: o projeto reporta um **recorte de Pernambuco
  (UF 26)** em todas as análises.

## 2. Problema

Secretarias municipais de educação e equipes de busca ativa escolar localizam
jovens fora da escola, mas o motivo da saída só é conhecido depois de uma visita e
de uma conversa. Até lá, o planejamento de vagas (EJA noturna, creche, transporte,
reforço) é feito com médias nacionais ou por intuição. A PNAD Contínua pergunta
diretamente o principal motivo da saída (quesito 34b, variável V3034B) para uma
amostra representativa do país, junto com o perfil sociodemográfico do jovem. Essa
informação existe, é pública, e não é usada para planejar a abordagem por perfil.

**Fora do escopo:** prever **quem** vai abandonar a escola (o dado não acompanha
estudantes matriculados); identificar pessoas; usar variáveis além do perfil
(sexo, idade, cor/raça, região, zona, renda); séries temporais.

## 3. Pergunta de ML

> **Dá para prever o principal motivo de abandono escolar a partir do perfil do
> jovem (sexo, idade, cor/raça, região, zona e renda domiciliar per capita)?**

Forma falsificável: *um classificador treinado nesses seis atributos atinge
F1-macro significativamente maior que os baselines triviais (classe majoritária e
sorteio estratificado), em validação cruzada agrupada por domicílio, com
Wilcoxon-Holm p < 0,05 e IC 95% da diferença acima de zero?* Se não atingir, a
resposta é "não com esses atributos", e isso é uma conclusão válida.

## 4. Decisão

> “Se o modelo indicar **‘precisava trabalhar’ com probabilidade ≥ 0,5** para um
> jovem localizado pela busca ativa, **a equipe de busca ativa da Secretaria
> Municipal de Educação** levará **à primeira visita, em até 15 dias**, a oferta de
> EJA/turno noturno e a orientação sobre programas de permanência (bolsa
> estudantil), **sem dispensar a pergunta aberta sobre o motivo**.”

Uso agregado (preferencial): somar as probabilidades previstas dos jovens fora da
escola de um território para estimar quantos devem precisar de cada tipo de oferta
(vagas noturnas, creche, apoio pedagógico) no planejamento do semestre.

- **Quem decide:** coordenação de busca ativa / planejamento da rede municipal.
- **Quando decide:** a cada lote de jovens localizados (mensal) e no planejamento semestral.
- **Custo do falso positivo:** a visita chega com a oferta errada (ex.: EJA noturna
  para quem saiu por gravidez). Custo baixo: a equipe ainda pergunta o motivo; perde
  tempo e corre o risco de reforçar estereótipo — por isso a probabilidade é só um
  ponto de partida.
- **Custo do falso negativo:** o jovem que saiu para trabalhar recebe abordagem
  genérica; a chance de retorno cai. Custo médio, porque é a classe mais frequente.
- **Consequência de não usar o modelo:** planejamento pela média nacional (prever
  sempre “trabalho”), que ignora gravidez, cuidado e acesso — justamente os motivos
  que exigem ofertas diferentes.

## 5. Formulação técnica

- **Tipo de aprendizado:** supervisionado — **classificação multiclasse** (6 classes).
- **Unidade de análise:** jovem de 14 a 29 anos que não frequenta escola e não
  concluiu o ensino médio.
- **Variável-alvo:** V3034B agrupada em 6 classes: precisava trabalhar; sem
  interesse; gravidez; afazeres domésticos/cuidado; acesso/financeiro (sem escola
  perto, sem vaga, sem dinheiro); outros.
- **Métrica principal:** **F1-macro**. As classes são desbalanceadas e cada motivo
  leva a uma ação diferente; a acurácia premiaria prever sempre “trabalho”.
- **Métricas secundárias:** acurácia balanceada, recall por classe, acurácia (só
  para comparação com o baseline).

## 6. Dados previstos

- **Fonte:** IBGE — PNAD Contínua, divulgação anual, 2º trimestre (módulo Educação),
  microdados 2023, 2024 e 2025.
  <https://ftp.ibge.gov.br/Trabalho_e_Rendimento/Pesquisa_Nacional_por_Amostra_de_Domicilios_continua/Anual/Microdados/Trimestre/Trimestre_2/>
- **Licença:** dados públicos do IBGE; reprodução permitida com citação da fonte.
- **Volume esperado:** dezenas de milhares de jovens no universo (centenas de
  milhares de pessoas por arquivo anual) × 6 atributos + alvo.
- **Risco de LGPD:** baixo — microdados já anonimizados pelo IBGE; o domicílio vira
  um código opaco usado só para agrupar a validação; nada é versionado.
- **Plano B:** PNAD Contínua 2016–2019 (mesmo questionário), ou recorte de um único ano.

## 7. Riscos e plano de contingência

| Risco | Probabilidade | Impacto | Mitigação |
| ----- | ------------- | ------- | --------- |
| base indisponível (servidor do IBGE fora) | baixa | alto | download manual pelo navegador; script reconhece o arquivo local |
| alvo mal definido | média | alto | agrupamento documentado dos 12 códigos; validação contra proporções publicadas pelo IBGE |
| desbalanceamento severo | alta | médio | F1-macro, `class_weight="balanced"`, análise por classe |
| vazamento entre treino e teste | média | alto | split por domicílio (`StratifiedGroupKFold`), pipeline scikit-learn |
| poder preditivo baixo (perfis iguais, motivos diferentes) | alta | médio | medir o “teto” por perfil na EDA; reportar honestamente |
| uso discriminatório (ex.: presumir gravidez por ser mulher) | média | alto | análise por subgrupo, declaração de usos inadequados, uso agregado |

## 8. O que faria o grupo mudar de rumo

- Se o IBGE mudar o layout e a V3034B deixar de existir: trocar para os anos que a contêm.
- Se o modelo não superar os baselines com significância: manter a conclusão
  negativa e deslocar a contribuição para o diagnóstico agregado por perfil.
- Se uma classe tiver menos de 2% dos casos: fundi-la em “outros” e documentar.
