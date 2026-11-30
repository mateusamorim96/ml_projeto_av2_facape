"""Download e conferência dos arquivos oficiais da PRF.

Os zips "Acidentes (Agrupados por ocorrência)" ficam no Google Drive da PRF,
linkados pelo portal de dados abertos. Se o arquivo já estiver em data/raw/
(baixado manualmente ou montado no container), ele é só conferido.
"""
from __future__ import annotations

import hashlib
from pathlib import Path


def sha256(caminho: Path) -> str:
    h = hashlib.sha256()
    with caminho.open("rb") as arq:
        for bloco in iter(lambda: arq.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def caminho_ano(raiz: Path, cfg: dict, ano: int) -> Path:
    return raiz / cfg["dados"]["raw"] / cfg["dados"]["padrao_arquivo"].format(ano=ano)


def baixar_ano(destino: Path, drive_id: str) -> None:
    """Baixa um zip do Google Drive da PRF (precisa de internet)."""
    import gdown

    destino.parent.mkdir(parents=True, exist_ok=True)
    print(f"[dados] baixando {destino.name} (drive id {drive_id})")
    saida = gdown.download(id=drive_id, output=str(destino), quiet=True)
    if not saida or not destino.is_file():
        raise SystemExit(
            f"Não consegui baixar {destino.name}. Baixe manualmente em "
            "https://www.gov.br/prf/pt-br/acesso-a-informacao/dados-abertos/dados-abertos-da-prf "
            f"(Agrupados por ocorrência) e salve como {destino}"
        )


def garantir_arquivos(raiz: Path, cfg: dict) -> dict[int, Path]:
    """Garante que todos os anos estão em data/raw e confere o sha256."""
    esperados: dict = cfg["dados"].get("sha256") or {}
    arquivos: dict[int, Path] = {}
    for ano, drive_id in sorted(cfg["dados"]["anos"].items()):
        ano = int(ano)
        destino = caminho_ano(raiz, cfg, ano)
        if not destino.is_file():
            baixar_ano(destino, str(drive_id))
        hash_atual = sha256(destino)
        esperado = esperados.get(ano) or esperados.get(str(ano))
        if esperado and esperado != hash_atual:
            raise SystemExit(
                f"[dados] sha256 de {destino.name} diferente do registrado.\n"
                f"  esperado: {esperado}\n  obtido:   {hash_atual}\n"
                "A PRF pode ter republicado o arquivo. Confira e atualize configs/base.yaml "
                "e docs/dicionario-de-dados.md antes de comparar resultados."
            )
        print(f"[dados] {destino.name} ok sha256={hash_atual[:16]}...")
        arquivos[ano] = destino
    return arquivos
