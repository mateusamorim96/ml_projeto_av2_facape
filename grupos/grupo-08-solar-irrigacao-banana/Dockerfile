# ============================================================
# Projeto AV2 de Machine Learning — imagem do grupo G08
# Imagem base fixada por digest SHA-256 para reprodutibilidade bit a bit
# ============================================================
FROM python:3.11-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONHASHSEED=42 \
    SEED=42 \
    MPLBACKEND=Agg \
    LOKY_MAX_CPU_COUNT=4

WORKDIR /app

# Dependencias primeiro: melhora o cache de build
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Um unico comando executa o pipeline completo de ponta a ponta
CMD ["python", "-m", "src.pipeline", "--config", "configs/base.yaml"]