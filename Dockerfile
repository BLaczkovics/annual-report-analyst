# Targets: app (default), ingest and evaluate. The app image holds no PDF, XBRL or PyTorch code.
FROM ghcr.io/astral-sh/uv:0.13.17@sha256:8378047194bd6f361220fb1a9af9cebb3f348ae967f2c7d5997d47fc3dd64fe9 AS uv

FROM python:3.12.16-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS base
ENV PATH=/venv/bin:$PATH PYTHONUNBUFFERED=1
WORKDIR /app
RUN useradd --uid 1000 --create-home analyst

# The reranker: 23 MB, Apache 2.0. make reranker copies the same files into models/.
FROM scratch AS reranker
ARG SOURCE=https://huggingface.co/Xenova/ms-marco-MiniLM-L-6-v2/resolve/a09144355adeed5f58c8ed011d209bf8ee5a1fec
ADD --chmod=644 --checksum=sha256:e9d8ebf845c413e981c175bfe49a3bfa9b3dcce2a3ba54875ee5df5a58639fbe $SOURCE/onnx/model_quantized.onnx /model.onnx
ADD --chmod=644 --checksum=sha256:d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66 $SOURCE/tokenizer.json /tokenizer.json

FROM base AS build
COPY --from=uv /uv /bin/uv
ENV UV_PROJECT_ENVIRONMENT=/venv UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-default-groups --no-install-project
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-default-groups

FROM build AS build-ingest
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-default-groups --group parse

FROM build-ingest AS build-evaluate
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-default-groups --group evaluate

# What reads PDFs. For reports that do not contain their fonts, the image needs some: Docling looks
# for tables in a picture of the page.
FROM base AS reader
RUN apt-get update && apt-get install --yes --no-install-recommends fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*
COPY --chown=analyst src ./src
COPY --chown=analyst ingest ./ingest
USER analyst
# Docling downloads its own models here, about 500 MB. Compose keeps them in a volume.
ENV TQDM_DISABLE=1
RUN mkdir /home/analyst/.cache

FROM reader AS ingest
COPY --from=build-ingest /venv /venv
ENTRYPOINT ["python", "-m", "ingest.run"]

# docker compose run --rm evaluate evaluation.extraction
FROM reader AS evaluate
COPY --from=build-evaluate /venv /venv
COPY --chown=analyst evaluation ./evaluation
COPY --from=reranker / ./models/ms-marco-minilm-l6/
ENTRYPOINT ["python", "-m"]

FROM base AS app
ENV STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_SERVER_ADDRESS=0.0.0.0 \
    STREAMLIT_SERVER_FILE_WATCHER_TYPE=none \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false \
    STREAMLIT_BROWSER_SERVER_ADDRESS=localhost \
    STREAMLIT_CLIENT_TOOLBAR_MODE=viewer
COPY --from=build /venv /venv
# With an owner: the files of a clone can be readable for nobody else, and COPY keeps that.
COPY --chown=analyst src ./src
COPY --chown=analyst data/analyst.duckdb ./data/
COPY --chown=analyst data/pages ./data/pages/
COPY --from=reranker / ./models/ms-marco-minilm-l6/
USER analyst
EXPOSE 8501
HEALTHCHECK --interval=10s --timeout=3s --start-period=30s --start-interval=1s CMD \
    ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8501/_stcore/health')"]
CMD ["streamlit", "run", "src/analyst/ui/app.py"]
