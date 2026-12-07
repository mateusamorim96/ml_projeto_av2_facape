# Evidência local de reprodução dos baselines

Em 04/12/2026, a imagem foi construída a partir do commit `675f7c3` com
Podman (compatível com Docker). A base foi baixada da release `base-v1.0` para um diretório temporário
e seu SHA-256 conferido: `53204c087c38f4c468f3d05e22d0eebf66f94e2b7599525bcef487a6b566763a`.
O contêiner recebeu essa base em volume somente de leitura e gravou os
resultados em outro diretório temporário. A saída foi:

```text
persistence_t-1  PR-AUC=0.1490  P=0.314 R=0.300 F1=0.307
majority_class   PR-AUC=0.0785  P=0.000 R=0.000 F1=0.000
2 linhas registradas em /app/reports/runs.csv
Tempo de execução: 0.232 segundos
```

Os resultados coincidem com os baselines registrados em
`reports/tables/comparacao_modelos.md`, dentro da tolerância absoluta de 0,0001.
O arquivo processado preexistente nesta máquina tinha outro hash
(`5fc704b7b3a31bc272681e4f468d62c71893c63284d690352d1c9c86bead58db`),
por isso não foi usado nesta verificação; uma diferença de hash, por si só,
não identifica a causa da diferença. O teste local não comprova execução por
outro integrante nem em outra máquina.
