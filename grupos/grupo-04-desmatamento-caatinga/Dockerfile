FROM python:3.13-slim@sha256:7249d5587b78209a006dc4a3b5340678f84ea729239193aa559962cd8c1fce50

ENV SEED=42
ENV PYTHONHASHSEED=42
WORKDIR /app

# libexpat1 é necessária para importar o rasterio; curl e ca-certificates baixam a base da release.
RUN apt-get update && apt-get install -y --no-install-recommends make libexpat1 curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

ARG GIT_COMMIT=desconhecido
ENV GIT_COMMIT=${GIT_COMMIT}
COPY Makefile ./
COPY configs/ ./configs/
COPY src/ ./src/
# Só HEAD e refs do .git (liberados no .dockerignore), para registrar o commit em
# reports/environment.json mesmo sem --build-arg GIT_COMMIT. O curinga .git* sempre
# casa com .gitignore, então o build também funciona sem a pasta .git (ex.: download em zip).
COPY .gitignore .git* /tmp/gitmeta/

CMD ["make", "reproduzir"]
