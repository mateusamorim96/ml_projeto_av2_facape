# ============================================================
# Projeto AV2 de Machine Learning — imagem do grupo G06
# Base fixada por tag. Para fixar também o digest:
#   docker pull python:3.11-slim
#   docker inspect --format='{{index .RepoDigests 0}}' python:3.11-slim
#   FROM python:3.11-slim@sha256:<digest>
# ============================================================
FROM python:3.11-slim

ARG GIT_COMMIT=sem-git
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONHASHSEED=42 \
    SEED=42 \
    MPLBACKEND=Agg \
    GIT_COMMIT=${GIT_COMMIT}

WORKDIR /app

# Dependências primeiro: melhora o cache de build
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Um único comando executa o pipeline completo (download -> EDA -> modelos -> avaliação)
CMD ["python", "-m", "src.pipeline", "--config", "configs/base.yaml"]
