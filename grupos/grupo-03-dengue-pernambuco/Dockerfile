# ============================================================
# Projeto AV2 de Machine Learning — imagem do grupo G03
# Base fixada por tag + digest SHA-256 oficial (python:3.11-slim).
# ============================================================
FROM python:3.11-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34

ARG GIT_COMMIT=sem-git-no-ambiente
ARG GIT_DIRTY=unknown

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONHASHSEED=42 \
    SEED=42 \
    MPLBACKEND=Agg \
    GIT_COMMIT=${GIT_COMMIT} \
    GIT_DIRTY=${GIT_DIRTY}

WORKDIR /app

# Dependências primeiro: melhora o cache de build
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN python -m src.provenance --write /app/source-provenance.json

# Um único comando executa o pipeline completo (preparação, modelagem e estatística)
CMD ["python", "-m", "src.pipeline", "--config", "configs/base.yaml", "--output-root", "/outputs"]
