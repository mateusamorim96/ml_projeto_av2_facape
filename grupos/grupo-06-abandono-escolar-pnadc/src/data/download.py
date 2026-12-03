"""Download reprodutível dos microdados da PNAD Contínua (IBGE).

Uso isolado:
    python -m src.data.download --config configs/base.yaml

O que faz:
  1. lista o diretório oficial do IBGE (url_base) e localiza, por expressão
     regular, o zip de cada ano e o arquivo de layout (input SAS);
  2. baixa para data/raw/ somente o que ainda não existe (data/raw/ é a única
     pasta em que este script escreve, e nenhum outro script escreve nela);
  3. calcula sha256 de cada arquivo e grava o manifesto em
     reports/tables/manifesto-dados.csv (versionável: URL + hash + data de acesso).

Se o download automático falhar (proxy, firewall), baixe manualmente pelo
navegador os arquivos listados em url_base e coloque-os em data/raw/: o script
reconhece arquivos locais pelo mesmo padrão de nome.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import re
import sys
import urllib.request
from datetime import date
from pathlib import Path

from src.utils import caminho, carregar_config, log, rel

USER_AGENT = "Mozilla/5.0 (projeto academico FACAPE ML)"


def _abrir(url: str, timeout: int = 60):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    return urllib.request.urlopen(req, timeout=timeout)


def listar_diretorio(url: str) -> list[str]:
    with _abrir(url) as resp:
        html = resp.read().decode("utf-8", errors="ignore")
    return sorted(set(re.findall(r'href="([^"?/][^"]*)"', html)))


def sha256(arquivo: Path) -> str:
    h = hashlib.sha256()
    with arquivo.open("rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def _baixar(url: str, destino: Path) -> None:
    tmp = destino.with_suffix(destino.suffix + ".parcial")
    log(f"baixando {url}")
    with _abrir(url, timeout=120) as resp, tmp.open("wb") as out:
        total = int(resp.headers.get("Content-Length") or 0)
        lido = 0
        proximo = 0.0
        while True:
            bloco = resp.read(1 << 20)
            if not bloco:
                break
            out.write(bloco)
            lido += len(bloco)
            if total and lido / total >= proximo:
                log(f"  {lido / 2**20:7.1f} / {total / 2**20:.1f} MB")
                proximo += 0.25
    tmp.replace(destino)


def _local(raw: Path, padrao: str) -> Path | None:
    achados = sorted(p for p in raw.iterdir() if re.fullmatch(padrao, p.name))
    return achados[-1] if achados else None


def obter_arquivos(cfg: dict) -> dict:
    """Garante layout + zips em data/raw/. Retorna {'layout': Path, 'zips': {ano: Path}}."""
    raw = caminho(cfg, "dados", "raw")
    url_base = cfg["dados"]["url_base"]
    alvos = {"layout": cfg["dados"]["padrao_layout"]}
    for ano in cfg["dados"]["anos"]:
        alvos[ano] = cfg["dados"]["padrao_zip"].format(ano=ano)

    faltando = {k: p for k, p in alvos.items() if _local(raw, p) is None}
    remotos: dict[str, list[str]] = {}
    if faltando:
        try:
            remotos["Dados/"] = listar_diretorio(url_base + "Dados/")
            remotos["Documentacao/"] = listar_diretorio(url_base + "Documentacao/")
        except OSError as exc:
            raise SystemExit(
                f"Nao foi possivel listar {url_base} ({exc}).\n"
                "Baixe manualmente os arquivos e coloque em data/raw/:\n  "
                + "\n  ".join(str(p) for p in faltando.values())
            ) from exc

    resultado: dict = {"zips": {}}
    linhas_manifesto = []
    for chave, padrao in alvos.items():
        local = _local(raw, padrao)
        sub = "Documentacao/" if chave == "layout" else "Dados/"
        if local is None:
            candidatos = sorted(n for n in remotos[sub] if re.fullmatch(padrao, n))
            if not candidatos:
                raise SystemExit(f"Arquivo '{padrao}' nao encontrado em {url_base}{sub}")
            nome = candidatos[-1]  # versão mais recente da revisão do IBGE
            local = raw / nome
            _baixar(url_base + sub + nome, local)
        else:
            log(f"ja existe em data/raw/: {local.name}")
        if chave == "layout":
            resultado["layout"] = local
        else:
            resultado["zips"][chave] = local
        linhas_manifesto.append(
            {
                "arquivo": local.name,
                "url": url_base + sub + local.name,
                "sha256": sha256(local),
                "bytes": local.stat().st_size,
                "data_verificacao": date.today().isoformat(),
            }
        )

    manifesto = caminho(cfg, "saidas", "tabelas") / "manifesto-dados.csv"
    with manifesto.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas_manifesto[0]))
        w.writeheader()
        w.writerows(linhas_manifesto)
    log(f"manifesto gravado em {rel(manifesto)}")
    return resultado


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Baixa os microdados da PNADC (2o trimestre).")
    parser.add_argument("--config", default="configs/base.yaml")
    args = parser.parse_args(argv)
    obter_arquivos(carregar_config(args.config))
    return 0


if __name__ == "__main__":
    sys.exit(main())
