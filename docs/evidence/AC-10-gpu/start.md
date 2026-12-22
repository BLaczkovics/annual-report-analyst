$ docker images --format {{.Repository}} {{.Size}}
strict-old 873MB
strict-new 873MB
annual-report-analyst-app 873MB
annual-report-analyst-evaluate 2.53GB
<none> 873MB
annual-report-analyst-ingest 2.47GB
ollama/ollama 5.13GB
ubuntu 78.2MB
moby/buildkit 248MB
$ docker ps --all --format {{.Names}}
trial-restart-ingest-1
trial-restart-models-1
strict-old
strict-new
$ docker volume ls --quiet
annual-report-analyst_ingest-cache
annual-report-analyst_models
trial-restart_tries
$ docker images --quiet --no-trunc annual-report-analyst-app
sha256:7efab811d67132c61d6dcdd8180bec3b69a914210380cb53ce8967f81d6a5e31
$ git clone --quiet --depth 1 --branch m6-release https://github.com/BLaczkovics/annual-report-analyst.git /tmp/tmpl1q96en_/annual-report-analyst

$ docker buildx create --name fresh-start --driver docker-container
fresh-start
$ docker compose build --builder fresh-start app
8 20.36  + requests==2.34.2
#18 20.36  + requests-toolbelt==1.0.0
#18 20.36  + rpds-py==2026.9.1
#18 20.36  + sniffio==1.3.1
#18 20.36  + starlette==1.10.0
#18 20.36  + streamlit==1.68.0
#18 20.36  + tenacity==9.2.1
#18 20.36  + tokenizers==0.23.3
#18 20.36  + tqdm==4.70.2
#18 20.36  + truststore==0.10.5
#18 20.36  + typing-extensions==4.16.0
#18 20.36  + typing-inspection==0.4.5
#18 20.36  + tzdata==2026.6
#18 20.36  + urllib3==2.8.1
#18 20.36  + uuid-utils==1.3.0
#18 20.36  + uvicorn==0.58.0
#18 20.36  + watchdog==7.1.1
#18 20.36  + websockets==17.4
#18 20.36  + xlsxwriter==3.3.6
#18 20.36  + xxhash==4.1.0
#18 20.36  + zstandard==0.26.0
#18 DONE 20.5s

#19 [build 4/5] COPY src ./src
#19 DONE 0.1s

#20 [build 5/5] RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-default-groups
#20 0.161 Resolved 166 packages in 1ms
#20 0.164    Building annual-report-analyst @ file:///app
#20 1.412       Built annual-report-analyst @ file:///app
#20 1.413 Prepared 1 package in 1.25s
#20 1.414 Installed 1 package in 0.87ms
#20 1.676 Bytecode compiled 5269 files in 261ms
#20 1.676  + annual-report-analyst==0.1.0 (from file:///app)
#20 DONE 1.7s

#21 [app 1/5] COPY --from=build /venv /venv
#21 DONE 1.8s

#22 [app 2/5] COPY --chown=analyst src ./src
#22 DONE 0.4s

#23 [app 3/5] COPY --chown=analyst data/analyst.duckdb ./data/
#23 DONE 0.3s

#24 [app 4/5] COPY --chown=analyst data/pages ./data/pages/
#24 DONE 0.2s

#25 [app 5/5] COPY --from=reranker / ./models/ms-marco-minilm-l6/
#25 DONE 0.2s

#26 exporting to docker image format
#26 exporting layers
#26 exporting layers 16.4s done
#26 exporting manifest sha256:74a615d212ee72e7dbfff8647555db097309d371a9460ae9e2a59d81b4db3e51 done
#26 exporting config sha256:6f9c269050c733943e90801e8b5b88adc310ec27bcbe5680fa9e7330ef211cb1 done
#26 sending tarball
#26 ...

#27 importing to docker
#27 loading layer c8e8bb7aff4c 93B / 93B
#27 loading layer 0a227ba1d2e9 3.31kB / 3.31kB
#27 loading layer 6ec94e331d60 557.06kB / 228.53MB
#27 loading layer 6ec94e331d60 49.58MB / 228.53MB 2.0s
#27 loading layer 6ec94e331d60 119.77MB / 228.53MB 4.0s
#27 loading layer 6ec94e331d60 212.80MB / 228.53MB 6.1s
#27 loading layer 2a245c884b1f 32.77kB / 108.11kB
#27 loading layer 3d5da11fda2f 98.30kB / 6.94MB
#27 loading layer b1544fd751a4 32.77kB / 1.16MB
#27 loading layer 40dd7dd65279 163.84kB / 16.11MB
#27 loading layer c8e8bb7aff4c 93B / 93B 6.9s done
#27 loading layer 0a227ba1d2e9 3.31kB / 3.31kB 6.9s done
#27 loading layer 6ec94e331d60 228.53MB / 228.53MB 6.9s done
#27 loading layer 2a245c884b1f 108.11kB / 108.11kB 0.2s done
#27 loading layer 3d5da11fda2f 6.94MB / 6.94MB 0.2s done
#27 loading layer b1544fd751a4 1.16MB / 1.16MB 0.2s done
#27 loading layer 40dd7dd65279 16.11MB / 16.11MB 0.1s done
#27 DONE 7.0s

#26 exporting to docker image format
#26 sending tarball 8.1s done
#26 DONE 24.5s

#28 resolving provenance for metadata file
#28 DONE 0.0s
 Image annual-report-analyst-app Building 
 Image annual-report-analyst-app Built
--- app built: 71 s after the start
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
--- page opens: 80 s after the start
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
11 min: Waiting for bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
11 min: Waiting for bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
12 min: Waiting for bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
12 min: Waiting for bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
13 min: Waiting for bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
13 min: Waiting for bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
14 min: Waiting for bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
14 min: Waiting for bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
The page can be used after 962 s
Notice: Models are loaded on the GPU.
Question: What were MOL's total assets in 2025?
Status: Done in 3.0 s
Answer: MOL's total assets in 2025 were HUF 8,193,438 million (Total assets 2025, MOL annual report 2025, PDF page 199).
--- first answer: 1046 s after the start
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
sha256:6f9c269050c733943e90801e8b5b88adc310ec27bcbe5680fa9e7330ef211cb1
$ docker image tag sha256:7efab811d67132c61d6dcdd8180bec3b69a914210380cb53ce8967f81d6a5e31 annual-report-analyst-app

$ docker image rm sha256:6f9c269050c733943e90801e8b5b88adc310ec27bcbe5680fa9e7330ef211cb1
Deleted: sha256:6f9c269050c733943e90801e8b5b88adc310ec27bcbe5680fa9e7330ef211cb1
Deleted: sha256:d98c3ee2800d262b4364e899ddbb4ba01684c4a97f8e7237e12dd996a8016762
Deleted: sha256:35d2d051da327b7de0017a803c39205ef73c974e029181e6eb31433ee2724c45
Deleted: sha256:cf59cae63a9adafd06cb7753b37f76c14a92337ae1c2c14c253313fa64e3f18a
Deleted: sha256:55962f0494b819307df7e509c15a7bf400bbeec8b040885419333427ec47b946
Deleted: sha256:944189412786095a9c49b9e8d168dc33ff34ba6ced95aecec6ee038ad46cd53f
Deleted: sha256:3bb09877eba9fb2f1567e5e1d0e56c700ae3e6dd94619a6a3b01a6f5693d0b43
Deleted: sha256:b6f86a5486a8d82512cb47a0f05ca0921e418015a3eb662820f57ac6b202d9b0
