# ============================================================
# Projeto AV2 de Machine Learning — imagem do grupo G07
# Base fixada por tag E digest (a tag sozinha pode mudar de conteúdo; o digest não).
# Para conferir/atualizar o digest:
#   docker buildx imagetools inspect python:3.11-slim
# ============================================================
FROM python:3.11-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONHASHSEED=42 \
    SEED=42 \
    MPLBACKEND=Agg

WORKDIR /app

# hash do commit para reports/environment.json (a imagem não tem git):
#   docker build --build-arg GIT_COMMIT=$(git rev-parse --short HEAD) -t grupo-07 .
ARG GIT_COMMIT=desconhecido
ENV GIT_COMMIT=${GIT_COMMIT}

# Dependências primeiro: melhora o cache de build
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Os dados brutos NÃO entram na imagem (.dockerignore): o pipeline baixa os zips
# oficiais da PRF e confere o sha256. Para reaproveitar um download, monte data/raw.
# Um único comando executa o pipeline completo
CMD ["python", "-m", "src.pipeline", "--config", "configs/base.yaml"]
