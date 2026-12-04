"""Download verificado dos dados brutos do SINISA (E6) - G02.

Os XLSX nao sao versionados (licenca das planilhas nao confirmada; ver
`docs/dicionario-de-dados.md`, secao 1). Para que `docker run` funcione em
ambiente limpo, esta etapa baixa os ZIPs oficiais do Ministerio das Cidades e
extrai para `data/raw/` apenas os dois arquivos de indicadores usados.

Os arquivos sao identificados pelo SHA-256 registrado na auditoria da E2, e nao
pelo nome: dentro dos ZIPs oficiais os nomes tem acentos corrompidos
("Agua" e "Retificacao" aparecem com bytes invalidos). Se nenhum membro do ZIP
tiver o hash esperado, o download para com erro: o arquivo oficial pode ter sido
republicado e a auditoria precisa ser refeita.

Uso isolado:  python -m src.data.baixar --config configs/base.yaml
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import tempfile
import urllib.request
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
USER_AGENT = "ml-projeto-av2-reprodutibilidade/1.0 (python-urllib)"


def _sha256_bytes(dados: bytes) -> str:
    return hashlib.sha256(dados).hexdigest().upper()


def _sha256_arquivo(caminho: Path) -> str:
    h = hashlib.sha256()
    with caminho.open("rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest().upper()


def _faltando(raw: Path, esperados: dict[str, str]) -> dict[str, str]:
    """Arquivos esperados ausentes em `raw/` ou com hash diferente."""
    return {
        nome: sha.upper()
        for nome, sha in esperados.items()
        if not (raw / nome).is_file() or _sha256_arquivo(raw / nome) != sha.upper()
    }


def _baixar(url: str, destino: Path, tentativas: int = 3) -> None:
    ultimo_erro: Exception | None = None
    for tentativa in range(1, tentativas + 1):
        try:
            pedido = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(pedido, timeout=120) as resposta, destino.open("wb") as f:
                shutil.copyfileobj(resposta, f, length=1 << 20)
            return
        except OSError as exc:  # URLError, timeout, conexao interrompida
            ultimo_erro = exc
            print(f"[download] tentativa {tentativa}/{tentativas} falhou: {exc}")
    raise SystemExit(
        f"nao foi possivel baixar {url}: {ultimo_erro}\n"
        "Sem internet? Baixe os ZIPs manualmente (links em docs/dicionario-de-dados.md, "
        "secao 1) e extraia os dois XLSX de 'Água - Base Municipal' em data/raw/."
    )


def garantir_dados_brutos(cfg: dict, raiz: Path = RAIZ) -> None:
    """Garante em `data/raw/` os XLSX auditados, baixando-os se necessario."""
    dados = cfg["dados"]
    raw = raiz / dados["raw"]
    raw.mkdir(parents=True, exist_ok=True)
    esperados: dict[str, str] = dados.get("sha256") or {}
    if not esperados:
        raise SystemExit("configs/base.yaml sem dados.sha256: nao ha como verificar o download")

    faltando = _faltando(raw, esperados)
    if not faltando:
        print(f"[download] dados brutos ja presentes e verificados em {dados['raw']}")
        return

    por_hash = {sha: nome for nome, sha in faltando.items()}
    with tempfile.TemporaryDirectory() as tmp:
        for url in dados.get("downloads", []):
            if not por_hash:
                break
            zip_local = Path(tmp) / Path(url).name
            print(f"[download] baixando {url}")
            _baixar(url, zip_local)
            with zipfile.ZipFile(zip_local) as zf:
                for membro in zf.infolist():
                    if membro.is_dir() or not membro.filename.lower().endswith(".xlsx"):
                        continue
                    if "Indicadores" not in membro.filename:
                        continue
                    conteudo = zf.read(membro)
                    nome = por_hash.pop(_sha256_bytes(conteudo), None)
                    if nome:
                        (raw / nome).write_bytes(conteudo)
                        print(f"[download] extraido e verificado (SHA-256): {nome}")

    if por_hash:
        nomes = ", ".join(por_hash.values())
        raise SystemExit(
            f"nenhum arquivo dos ZIPs oficiais tem o SHA-256 auditado na E2 para: {nomes}. "
            "O Ministerio pode ter republicado os dados; refaca a auditoria (E2)."
        )


def main() -> None:
    import yaml

    parser = argparse.ArgumentParser(description="Baixa e verifica os dados do SINISA.")
    parser.add_argument("--config", default="configs/base.yaml")
    args = parser.parse_args()
    cfg = yaml.safe_load((RAIZ / args.config).read_text(encoding="utf-8"))
    garantir_dados_brutos(cfg)


if __name__ == "__main__":
    main()
