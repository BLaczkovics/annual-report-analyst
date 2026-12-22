$ docker images --format {{.Repository}} {{.Size}}
annual-report-analyst-ingest 2.47GB
annual-report-analyst-app 873MB
<none> 873MB
<none> 873MB
<none> 873MB
annual-report-analyst-evaluate 2.53GB
<none> 873MB
<none> 2.47GB
ollama/ollama 5.13GB
ubuntu 78.2MB
moby/buildkit 248MB
$ docker ps --all --format {{.Names}}
annual-report-analyst-app-1
annual-report-analyst-models-1
annual-report-analyst-ollama-1
$ docker volume ls --quiet
annual-report-analyst_ingest-cache
annual-report-analyst_models
$ docker images --quiet --no-trunc annual-report-analyst-app
sha256:95039bb2d62cc77f3a9ff57138328391351e7f832aac0d6f1d06efbb0ce72c81
$ git clone --quiet --depth 1 --branch m6-release https://github.com/BLaczkovics/annual-report-analyst.git /tmp/tmp7wlbgg3s/annual-report-analyst

$ docker buildx create --name fresh-start --driver docker-container
fresh-start
$ docker compose build --builder fresh-start app
aml==6.0.5
#18 30.27  + referencing==0.37.0
#18 30.27  + requests==2.34.2
#18 30.27  + requests-toolbelt==1.0.0
#18 30.27  + rpds-py==2026.9.1
#18 30.27  + sniffio==1.3.1
#18 30.27  + starlette==1.10.0
#18 30.27  + streamlit==1.68.0
#18 30.27  + tenacity==9.2.1
#18 30.27  + tokenizers==0.23.3
#18 30.27  + tqdm==4.70.2
#18 30.27  + truststore==0.10.5
#18 30.27  + typing-extensions==4.16.0
#18 30.27  + typing-inspection==0.4.5
#18 30.27  + tzdata==2026.6
#18 30.27  + urllib3==2.8.1
#18 30.27  + uuid-utils==1.3.0
#18 30.27  + uvicorn==0.58.0
#18 30.27  + watchdog==7.1.1
#18 30.27  + websockets==17.4
#18 30.27  + xlsxwriter==3.3.6
#18 30.27  + xxhash==4.1.0
#18 30.27  + zstandard==0.26.0
#18 DONE 31.0s

#19 [build 4/5] COPY src ./src
#19 DONE 0.3s

#20 [build 5/5] RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-default-groups
#20 0.320 Resolved 166 packages in 1ms
#20 0.323    Building annual-report-analyst @ file:///app
#20 1.713       Built annual-report-analyst @ file:///app
#20 1.715 Prepared 1 package in 1.39s
#20 1.716 Installed 1 package in 0.80ms
#20 1.850 Bytecode compiled 5269 files in 134ms
#20 1.850  + annual-report-analyst==0.1.0 (from file:///app)
#20 DONE 1.9s

#21 [app 1/5] COPY --from=build /venv /venv
#21 DONE 2.3s

#22 [app 2/5] COPY --chown=analyst src ./src
#22 DONE 0.2s

#23 [app 3/5] COPY --chown=analyst data/analyst.duckdb ./data/
#23 DONE 0.1s

#24 [app 4/5] COPY --chown=analyst data/pages ./data/pages/
#24 DONE 0.1s

#25 [app 5/5] COPY --from=reranker / ./models/ms-marco-minilm-l6/
#25 DONE 0.1s

#26 exporting to docker image format
#26 exporting layers
#26 exporting layers 16.4s done
#26 exporting manifest sha256:8b42eee9bd9621f42e2b57168e2d23d4a7c0299168383eb4d528b0f687999bed 0.0s done
#26 exporting config sha256:d55ba4d0b252a4e2588d1af901b6adbdced6f3d4c00aa9abeb884d9c49316732 0.0s done
#26 sending tarball
#26 ...

#27 importing to docker
#27 loading layer a19d8244f6d6 93B / 93B
#27 loading layer d306f4d9e38f 3.31kB / 3.31kB
#27 loading layer 92d3efc55dc7 557.06kB / 228.53MB
#27 loading layer 92d3efc55dc7 61.28MB / 228.53MB 2.0s
#27 loading layer 92d3efc55dc7 138.71MB / 228.53MB 4.0s
#27 loading layer dea7d7224a62 32.77kB / 108.87kB
#27 loading layer c9b192ee0173 98.30kB / 6.94MB
#27 loading layer adce9b942f47 32.77kB / 1.16MB
#27 loading layer 978b8e6e5b9f 163.84kB / 16.11MB
#27 loading layer c9b192ee0173 6.94MB / 6.94MB 0.3s done
#27 loading layer a19d8244f6d6 93B / 93B 6.5s done
#27 loading layer d306f4d9e38f 3.31kB / 3.31kB 6.5s done
#27 loading layer 92d3efc55dc7 228.53MB / 228.53MB 6.4s done
#27 loading layer dea7d7224a62 108.87kB / 108.87kB 0.4s done
#27 loading layer adce9b942f47 1.16MB / 1.16MB 0.2s done
#27 loading layer 978b8e6e5b9f 16.11MB / 16.11MB 0.2s done
#27 DONE 6.5s

#26 exporting to docker image format
#26 sending tarball 7.6s done
#26 DONE 24.1s

#28 resolving provenance for metadata file
#28 DONE 0.0s
 Image annual-report-analyst-app Building 
 Image annual-report-analyst-app Built
--- app built: 85 s after the start
$ cp docker/gpu.env .env

$ docker compose up --detach
Network fresh_default Creating 
 Volume fresh_models Creating 
 Volume fresh_models Created 
 Network fresh_default Created 
 Container fresh-ollama-1 Creating 
 Container fresh-ollama-1 Created 
 Container fresh-models-1 Creating 
 Container fresh-app-1 Creating 
 Container fresh-app-1 Created 
 Container fresh-models-1 Created 
 Container fresh-ollama-1 Starting 
 Container fresh-ollama-1 Started 
 Container fresh-ollama-1 Waiting 
 Container fresh-ollama-1 Healthy 
 Container fresh-models-1 Starting 
 Container fresh-app-1 Starting 
 Container fresh-models-1 Started 
 Container fresh-app-1 Started
app: healthy
http://localhost:8501: 200
--- page opens: 93 s after the start
$ docker compose exec -T app python -c (clicks the first example)
0 min: Waiting for qwen3:8b and bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
1 min: Waiting for qwen3:8b and bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
1 min: Waiting for qwen3:8b and bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
2 min: Waiting for qwen3:8b and bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
2 min: Waiting for qwen3:8b and bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
3 min: Waiting for qwen3:8b and bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
3 min: Waiting for qwen3:8b and bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
4 min: Waiting for qwen3:8b and bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
4 min: Waiting for qwen3:8b and bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
5 min: Waiting for qwen3:8b and bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
5 min: Waiting for qwen3:8b and bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
6 min: Waiting for qwen3:8b and bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
6 min: Waiting for qwen3:8b and bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
7 min: Waiting for qwen3:8b and bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
7 min: Waiting for qwen3:8b and bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
8 min: Waiting for qwen3:8b and bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
8 min: Waiting for qwen3:8b and bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
9 min: Waiting for qwen3:8b and bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
9 min: Waiting for qwen3:8b and bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
10 min: Waiting for qwen3:8b and bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
10 min: Waiting for qwen3:8b and bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
11 min: Waiting for qwen3:8b and bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
11 min: Waiting for qwen3:8b and bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
12 min: Waiting for qwen3:8b and bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
12 min: Waiting for qwen3:8b and bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
13 min: Waiting for qwen3:8b and bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
13 min: Waiting for qwen3:8b and bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
14 min: Waiting for qwen3:8b and bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
14 min: Waiting for qwen3:8b and bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
15 min: Waiting for qwen3:8b and bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
15 min: Waiting for qwen3:8b and bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
16 min: Waiting for qwen3:8b and bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
16 min: Waiting for qwen3:8b and bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
17 min: Waiting for qwen3:8b and bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
17 min: Waiting for bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
18 min: Waiting for bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
18 min: Waiting for bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
19 min: Waiting for bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
19 min: Waiting for bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
20 min: Waiting for bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
20 min: Waiting for bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
21 min: Waiting for bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
21 min: Waiting for bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
The page can be used after 1387 s
Notice: Models are loaded on the GPU.
Question: What were MOL's total assets in 2025?
Status: Done in 3.0 s
Answer: MOL's total assets in 2025 were HUF 8,193,438 million (Total assets 2025, MOL annual report 2025, PDF page 199).
--- first answer: 1484 s after the start
$ docker compose --profile replay down --volumes
Container fresh-models-1 Stopping 
 Container fresh-app-1 Stopping 
 Container fresh-models-1 Stopped 
 Container fresh-models-1 Removing 
 Container fresh-models-1 Removed 
 Container fresh-app-1 Stopped 
 Container fresh-app-1 Removing 
 Container fresh-app-1 Removed 
 Container fresh-ollama-1 Stopping 
 Container fresh-ollama-1 Stopped 
 Container fresh-ollama-1 Removing 
 Container fresh-ollama-1 Removed 
 Volume fresh_models Removing 
 Network fresh_default Removing 
 Network fresh_default Removed 
 Volume fresh_models Removed
$ docker buildx rm --force fresh-start
fresh-start removed
$ docker images --quiet --no-trunc annual-report-analyst-app
sha256:d55ba4d0b252a4e2588d1af901b6adbdced6f3d4c00aa9abeb884d9c49316732
$ docker image tag sha256:95039bb2d62cc77f3a9ff57138328391351e7f832aac0d6f1d06efbb0ce72c81 annual-report-analyst-app

$ docker image rm sha256:d55ba4d0b252a4e2588d1af901b6adbdced6f3d4c00aa9abeb884d9c49316732
Deleted: sha256:d55ba4d0b252a4e2588d1af901b6adbdced6f3d4c00aa9abeb884d9c49316732
Deleted: sha256:392d301a9ae6e4469b1618aaf2599ab0e6b284da811af6f5507d0a99a218b9a8
Deleted: sha256:a39e4f7348e4f40e2ec8ccfa1fb00da642651b7278168a9985b0a97e69ba68be
Deleted: sha256:ff98e3fd1410a7d9fa4589da5451edf4e4426c3549d71bacb8f1d0525c071e6d
Deleted: sha256:139b83f823eaa44533b0942e994ef585a07a4771d0704e23ddcef84f2146561f
Deleted: sha256:2f1638cde9a7a73058f237ad9a8d04178eba4bded56d6f339938450619b4065e
Deleted: sha256:fff96e0fb1df0485af3453196f8295129968bd0f1c43786cd4709531866e4aa0
Deleted: sha256:bca2b4cb5dd4313f1eaf2eeeb1bcebbebe1747f0e2b934094f593079fd3c75d4
