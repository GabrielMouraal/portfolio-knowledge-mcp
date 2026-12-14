FROM python:3.12-slim

WORKDIR /app

# Instala dependências do sistema necessárias para compilação leve
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Pré-baixa o modelo de embeddings do fastembed na imagem para evitar cold start lento
RUN python -c "from fastembed import TextEmbedding; TextEmbedding(model_name='BAAI/bge-small-en-v1.5')"

COPY ./app ./app

# O Cloud Run injeta a variável PORT automaticamente (padrão 8080)
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-7860}"]