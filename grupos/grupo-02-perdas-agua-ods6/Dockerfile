# ============================================================
# Projeto AV2 de Machine Learning — imagem do grupo G02
# Perdas de água no Nordeste (ODS 6, meta 6.4)
#
#   docker build -t grupo-02 --build-arg GIT_COMMIT=$(git rev-parse --short HEAD) .
#   docker run --rm grupo-02
#
# O container baixa os dados oficiais do SINISA (conferindo o SHA-256 da E2)
# e executa o pipeline inteiro. Para guardar as saídas no host, monte volumes
# (ver README, seção 4).
# ============================================================

# python:3.11-slim fixado por digest (conferido em 2026-11-30)
FROM python:3.11-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34

# hash do commit gravado em reports/environment.json (não há .git na imagem)
ARG GIT_COMMIT=sem-git

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONHASHSEED=42 \
    SEED=42 \
    MPLBACKEND=Agg \
    GIT_COMMIT=${GIT_COMMIT} \
    EXECUCAO=docker

WORKDIR /app

# Dependências primeiro: melhora o cache de build
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Um único comando executa o pipeline completo:
# download -> dados -> features -> modelos -> avaliacao -> final
CMD ["python", "-m", "src.pipeline", "--config", "configs/base.yaml"]
