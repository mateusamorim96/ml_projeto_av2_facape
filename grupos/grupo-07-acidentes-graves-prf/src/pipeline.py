#!/usr/bin/env python3
"""Pipeline ponta a ponta do grupo G07 (acidentes graves nas rodovias federais de PE).

Uso:
    python -m src.pipeline --config configs/base.yaml
    python -m src.pipeline --config configs/base.yaml --etapa preparacao

Contrato deste esqueleto:
  1. le a configuracao YAML em `configs/base.yaml`;
  2. valida o ambiente e registra `reports/environment.json`;
  3. executa as etapas em ordem: dados -> features -> modelos -> avaliacao;
  4. grava tabelas em `reports/tables/` e figuras em `reports/figures/`.

O Docker executa AQUI. O notebook de EDA so le a base que a etapa "dados" gera.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import random
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


# ----------------------------------------------------------------- utilidades


def carregar_config(caminho: Path) -> dict:
    """Le o YAML de configuracao (dependencia: pyyaml)."""
    try:
        import yaml
    except ModuleNotFoundError as exc:  # pragma: no cover
        raise SystemExit("Falta pyyaml. Rode: pip install -r requirements.txt") from exc
    if not caminho.is_file():
        raise SystemExit(f"Config nao encontrada: {caminho}")
    with caminho.open(encoding="utf-8") as arquivo:
        return yaml.safe_load(arquivo)


def fixar_sementes(seed: int) -> None:
    """Fixa sementes de random/numpy para reprodutibilidade."""
    os.environ["PYTHONHASHSEED"] = str(seed)
    random.seed(seed)
    try:
        import numpy as np

        np.random.seed(seed)
    except ModuleNotFoundError:
        pass


def versao_git() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            cwd=RAIZ,
            timeout=10,
        ).stdout.strip() or os.environ.get("GIT_COMMIT", "sem-git")
    except (OSError, subprocess.SubprocessError):
        return os.environ.get("GIT_COMMIT", "sem-git")


def registrar_ambiente(cfg: dict, destino: Path) -> None:
    """Grava reports/environment.json (exigido na E6)."""
    import importlib.metadata as md

    pacotes = sorted(
        {d.split("==")[0].strip().lower() for d in _requirements() if d.strip()}
    )
    versoes = {}
    for pacote in pacotes:
        try:
            versoes[pacote] = md.version(pacote)
        except md.PackageNotFoundError:
            versoes[pacote] = "nao instalado"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(
        json.dumps(
            {
                "gerado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "commit": versao_git(),
                "python": platform.python_version(),
                "plataforma": platform.platform(),
                "seed": cfg.get("project", {}).get("seed"),
                "grupo": cfg.get("project", {}).get("grupo"),
                "pacotes": versoes,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )


def _requirements() -> list[str]:
    arquivo = RAIZ / "requirements.txt"
    if not arquivo.is_file():
        return []
    linhas = arquivo.read_text(encoding="utf-8").splitlines()
    return [
        ln.split("#")[0].strip()
        for ln in linhas
        if ln.strip() and not ln.strip().startswith("-")
    ]


# -------------------------------------------------------------------- etapas
#
# Cada etapa grava o que a próxima precisa em data/processed/ (não versionado),
# então dá para rodar uma etapa isolada com --etapa.


def _proc(cfg: dict) -> Path:
    destino = RAIZ / cfg["dados"]["processed"]
    destino.mkdir(parents=True, exist_ok=True)
    return destino


def _tabelas(cfg: dict) -> Path:
    return RAIZ / cfg["saidas"]["tabelas"]


def _figuras(cfg: dict) -> Path:
    return RAIZ / cfg["saidas"]["figuras"]


def _ler_base(cfg: dict):
    import pandas as pd

    caminho = _proc(cfg) / cfg["dados"]["arquivo"]
    if not caminho.is_file():
        raise SystemExit(f"{caminho} não existe: rode antes a etapa 'dados'")
    return pd.read_csv(caminho, dtype={"br": "string", "id": "string"})


def etapa_dados(cfg: dict) -> None:
    """Baixa/confere os zips da PRF, padroniza os anos, recorta a UF e cria o alvo."""
    from src.data.baixar import garantir_arquivos, sha256
    from src.data.carregar import carregar_base
    from src.evaluation.relatorios import salvar_tabela

    import pandas as pd

    arquivos = garantir_arquivos(RAIZ, cfg)
    base, resumo = carregar_base(arquivos, cfg["dados"]["uf"])
    resumo["sha256"] = [sha256(arquivos[a]) for a in resumo["ano"]]
    resumo["graves_uf"] = base.groupby("ano")["acidente_grave"].sum().reindex(resumo["ano"]).to_numpy()
    resumo["prevalencia_uf"] = base.groupby("ano")["acidente_grave"].mean().reindex(resumo["ano"]).to_numpy()
    base.to_csv(_proc(cfg) / cfg["dados"]["arquivo"], index=False)
    salvar_tabela(resumo, _tabelas(cfg) / "tabela-dados-por-ano")
    nulos = (base.isna().mean() * 100).round(2).rename("pct_nulos").reset_index().rename(columns={"index": "coluna"})
    salvar_tabela(nulos, _tabelas(cfg) / "tabela-nulos")
    fatores = []
    for col in ["fase_dia", "tipo_pista", "uso_solo", "condicao_metereologica"]:
        g = base.groupby(col)["acidente_grave"].agg(["size", "mean"]).reset_index()
        fatores.append(g.rename(columns={col: "valor", "size": "n", "mean": "prevalencia"}).assign(grupo=col))
    salvar_tabela(pd.concat(fatores)[["grupo", "valor", "n", "prevalencia"]], _tabelas(cfg) / "tabela-gravidade-por-fator")
    print(f"[dados] {len(base)} acidentes em {cfg['dados']['uf']} "
          f"({resumo.attrs.get('duplicados_removidos', 0)} duplicados removidos); "
          f"prevalência do alvo = {base['acidente_grave'].mean():.3f}")


def etapa_features(cfg: dict) -> None:
    """Separa o ano de teste ANTES de qualquer ajuste e confere o pré-processamento."""
    from src.evaluation.relatorios import salvar_tabela
    from src.features.atributos import construir_preprocessador, preparar_X

    import pandas as pd

    base = _ler_base(cfg)
    ano_teste = int(cfg["dados"]["ano_teste"])
    treino = base[base["ano"] < ano_teste].reset_index(drop=True)
    teste = base[base["ano"] == ano_teste].reset_index(drop=True)
    treino.to_csv(_proc(cfg) / "treino.csv", index=False)
    teste.to_csv(_proc(cfg) / "teste.csv", index=False)
    # o pré-processador é ajustado só no treino (aqui apenas para registrar a dimensão)
    prep = construir_preprocessador(cfg).fit(preparar_X(treino, cfg))
    n_atributos = len(prep.get_feature_names_out())
    split = pd.DataFrame([
        {"conjunto": f"treino/validação ({treino['ano'].min()}–{treino['ano'].max()})", "acidentes": len(treino),
         "graves": int(treino["acidente_grave"].sum()), "prevalencia": treino["acidente_grave"].mean()},
        {"conjunto": f"teste ({ano_teste})", "acidentes": len(teste),
         "graves": int(teste["acidente_grave"].sum()), "prevalencia": teste["acidente_grave"].mean()},
    ])
    split["atributos_codificados"] = n_atributos
    salvar_tabela(split, _tabelas(cfg) / "tabela-split")
    print(f"[features] treino={len(treino)} teste={len(teste)} atributos após encoding={n_atributos}")


def etapa_modelos(cfg: dict) -> None:
    """Busca de hiperparâmetros em CV interna (só treino) e log em experiments/runs.csv."""
    from src.evaluation.relatorios import salvar_tabela
    from src.features.atributos import preparar_X
    from src.models.modelos import NOMES, ajustar_hiperparametros, linhas_da_busca, registrar_runs

    import pandas as pd

    treino = pd.read_csv(_proc(cfg) / "treino.csv", dtype={"br": "string", "id": "string"})
    X, y = preparar_X(treino, cfg), treino[cfg["dados"]["alvo"]]
    seed = int(cfg["project"]["seed"])
    escolhidos, linhas_runs = {}, []
    for chave in ["referencia", "baseline", "familia_1", "familia_2", "familia_3"]:
        print(f"[modelos] busca: {NOMES[chave]}")
        melhores, resultados = ajustar_hiperparametros(cfg, chave, X, y)
        escolhidos[chave] = melhores
        linhas_runs += linhas_da_busca(chave, resultados, seed, versao_git(), cfg["busca"]["scoring"])
    registrar_runs(RAIZ / cfg["saidas"]["runs"], linhas_runs)
    (_proc(cfg) / "melhores-parametros.json").write_text(json.dumps(escolhidos, indent=2, default=str), encoding="utf-8")
    runs = pd.DataFrame(linhas_runs)
    melhor_por_modelo = runs.sort_values("valor_validacao", ascending=False).groupby("modelo", sort=False).head(1)
    salvar_tabela(melhor_por_modelo[["modelo", "familia", "hiperparametros", "valor_treino", "valor_validacao", "desvio"]],
                  _tabelas(cfg) / "tabela-comparativa-preliminar")


def etapa_avaliacao(cfg: dict) -> None:
    """CV 5x10 com folds idênticos, testes, limiar, teste final no ano guardado, figuras e erros."""
    from src.evaluation import avaliacao as av
    from src.evaluation.relatorios import escrever_numeros, numeros_extras, salvar_tabela, tabelas_artigo
    from src.features.atributos import preparar_X
    from src.models.modelos import NOMES, montar_pipeline

    import numpy as np
    import pandas as pd

    seed = int(cfg["project"]["seed"])
    treino = pd.read_csv(_proc(cfg) / "treino.csv", dtype={"br": "string", "id": "string"})
    teste = pd.read_csv(_proc(cfg) / "teste.csv", dtype={"br": "string", "id": "string"})
    alvo = cfg["dados"]["alvo"]
    X, y = preparar_X(treino, cfg), treino[alvo]
    Xt, yt = preparar_X(teste, cfg), teste[alvo].to_numpy()
    escolhidos = json.loads((_proc(cfg) / "melhores-parametros.json").read_text(encoding="utf-8"))
    pipelines = {NOMES[c]: montar_pipeline(cfg, c, params=p) for c, p in escolhidos.items()}

    notas, oof = av.cv_repetida(cfg, pipelines, X, y)
    salvar_tabela(notas, _tabelas(cfg) / "tabela-cv-folds", latex=False)
    resumo = av.resumo_cv(notas, len(y), cfg)
    salvar_tabela(resumo, _tabelas(cfg) / "tabela-cv-resumo")
    comparacoes, friedman = av.testes_estatisticos(notas, resumo, len(y), cfg)
    salvar_tabela(comparacoes, _tabelas(cfg) / "tabela-testes-estatisticos")
    campeao = resumo.loc[0, "modelo"]
    prevalencia = float(y.mean())

    # limiar escolhido nas previsões fora do fold (treino), aplicado no teste
    limiar = av.escolher_limiar(y.to_numpy(), oof[campeao], cfg["validacao"]["recall_alvo"])
    m_oof = av.metricas_no_limiar(y.to_numpy(), oof[campeao], limiar)

    # modelos finais: ajustados em todo o treino, avaliados uma única vez no ano de teste
    finais = {nome: pipe.fit(X, y) for nome, pipe in pipelines.items()}
    probs = {nome: m.predict_proba(Xt)[:, 1] for nome, m in finais.items()}
    teste_tab = pd.DataFrame([{
        "modelo": nome, "auc_pr_teste": av.average_precision_score(yt, p), "roc_auc_teste": av.roc_auc_score(yt, p),
    } for nome, p in probs.items()]).sort_values("auc_pr_teste", ascending=False)
    salvar_tabela(teste_tab, _tabelas(cfg) / "tabela-teste-final")
    m_teste = av.metricas_no_limiar(yt, probs[campeao], limiar)
    limiar_tab = pd.DataFrame([{"conjunto": "fora do fold (treino)", **m_oof}, {"conjunto": f"teste {cfg['dados']['ano_teste']}", **m_teste}])
    salvar_tabela(limiar_tab, _tabelas(cfg) / "tabela-limiar-decisao")

    imp = av.importancia_permutacao(finais[campeao], Xt, yt, seed)
    salvar_tabela(imp, _tabelas(cfg) / "tabela-importancia-atributos")
    sub = av.subgrupos(teste.assign(br=teste["br"].fillna("ausente")), yt, probs[campeao], limiar,
                       ["fase_dia", "uso_solo", "tipo_pista", "br"])
    salvar_tabela(sub, _tabelas(cfg) / "tabela-subgrupos")
    erros = av.tres_erros(teste, yt, probs[campeao], limiar)
    salvar_tabela(erros, _tabelas(cfg) / "tabela-tres-erros")

    fig = _figuras(cfg)
    av.figura_comparacao(resumo, prevalencia, fig / "figura-comparacao-modelos.png")
    av.figura_curvas_pr(yt, probs, float(yt.mean()), fig / "figura-curvas-pr-teste.png", cfg["dados"]["ano_teste"])
    av.figura_matriz(m_teste, fig / "figura-matriz-confusao.png",
                     f"{campeao} no teste ({cfg['dados']['ano_teste']}), limiar {limiar:.3f}")
    av.figura_importancia(imp, fig / "figura-importancia-atributos.png")
    av.figura_subgrupos(sub, fig / "figura-subgrupos.png")

    # números citados no artigo (nada digitado à mão)
    linha = lambda nome: resumo.set_index("modelo").loc[nome]
    segundo = resumo.loc[1, "modelo"]
    comp2 = comparacoes.iloc[0]
    escrever_numeros(_tabelas(cfg) / "numeros.tex", {
        "nTreino": f"{len(y):,}".replace(",", "."), "nTeste": f"{len(yt):,}".replace(",", "."), "prevTreino": f"{prevalencia:.3f}", "prevTeste": f"{yt.mean():.3f}",
        "campeao": campeao, "segundo": segundo,
        "aucCampeao": f"{linha(campeao)['auc_pr_media']:.3f}",
        "icCampeaoInf": f"{linha(campeao)['auc_pr_ic95_inf']:.3f}", "icCampeaoSup": f"{linha(campeao)['auc_pr_ic95_sup']:.3f}",
        "aucSegundo": f"{linha(segundo)['auc_pr_media']:.3f}",
        "aucBaseline": f"{linha(NOMES['baseline'])['auc_pr_media']:.3f}",
        "aucDummy": f"{linha(NOMES['referencia'])['auc_pr_media']:.3f}",
        "rocCampeao": f"{linha(campeao)['roc_auc_media']:.3f}",
        "difSegundo": f"{comp2['diferenca_media_auc_pr']:.3f}", "difSegundoInf": f"{comp2['ic95_inf']:.3f}",
        "difSegundoSup": f"{comp2['ic95_sup']:.3f}", "pSegundo": f"{comp2['p_valor_holm']:.2g}", "pSegundoT": f"{comp2['p_t_corrigido_holm']:.2f}",
        "sigSegundo": comp2["significativo"],
        "efeitoSegundo": f"{comp2['efeito_rank_bisserial']:.2f}",
        "friedmanEst": f"{friedman['friedman_estatistica']:.1f}", "friedmanP": f"{friedman['friedman_p']:.2g}",
        "limiar": f"{limiar:.3f}", "recallOof": f"{m_oof['recall']:.2f}", "precisaoOof": f"{m_oof['precisao']:.2f}",
        "recallTeste": f"{m_teste['recall']:.2f}", "precisaoTeste": f"{m_teste['precisao']:.2f}",
        "alertasTeste": f"{100 * m_teste['alertas_pct']:.0f}",
        "aucTesteCampeao": f"{teste_tab.set_index('modelo').loc[campeao, 'auc_pr_teste']:.3f}",
        "atributoTop": imp.loc[0, "atributo"], "atributoSegundo": imp.loc[1, "atributo"],
        "nFolds": len(notas[notas["modelo"] == campeao]),
    }, inteiros_com_ponto=("nTreino", "nTeste"))
    tabelas_artigo(_tabelas(cfg))
    numeros_extras(_tabelas(cfg))
    print(f"[avaliacao] campeão={campeao} AUC-PR={linha(campeao)['auc_pr_media']:.3f} "
          f"limiar={limiar:.3f} recall teste={m_teste['recall']:.2f} precisão teste={m_teste['precisao']:.2f}")


ETAPAS = {
    "dados": etapa_dados,
    "features": etapa_features,
    "modelos": etapa_modelos,
    "avaliacao": etapa_avaliacao,
}


# ---------------------------------------------------------------------- main


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Pipeline do projeto AV2 (G07).")
    parser.add_argument("--config", default="configs/base.yaml")
    parser.add_argument(
        "--etapa",
        choices=sorted(ETAPAS),
        help="executa apenas uma etapa (default: todas, em ordem)",
    )
    parser.add_argument(
        "--somente-ambiente",
        action="store_true",
        help="apenas valida config e grava reports/environment.json",
    )
    args = parser.parse_args(argv)

    cfg = carregar_config(RAIZ / args.config)
    seed = int(cfg.get("project", {}).get("seed", 42))
    fixar_sementes(seed)

    for chave in ("tabelas", "figuras"):
        (RAIZ / cfg["saidas"][chave]).mkdir(parents=True, exist_ok=True)
    registrar_ambiente(cfg, RAIZ / cfg["saidas"]["ambiente"])
    print(f"[pipeline] grupo={cfg['project'].get('grupo')} seed={seed} commit={versao_git()}")

    if args.somente_ambiente:
        print("[pipeline] ambiente registrado; etapas nao executadas")
        return 0

    ordem = [args.etapa] if args.etapa else ["dados", "features", "modelos", "avaliacao"]
    for nome in ordem:
        print(f"[pipeline] etapa: {nome}")
        ETAPAS[nome](cfg)
    print("[pipeline] concluido")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
