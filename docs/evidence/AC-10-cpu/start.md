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
$ git clone --quiet --depth 1 --branch m6-release https://github.com/BLaczkovics/annual-report-analyst.git /tmp/tmpjbqy9c3k/annual-report-analyst

$ docker buildx create --name fresh-start --driver docker-container
fresh-start
$ docker compose build --builder fresh-start app
.39  + pyyaml==6.0.5
#18 38.39  + referencing==0.37.0
#18 38.39  + requests==2.34.2
#18 38.39  + requests-toolbelt==1.0.0
#18 38.39  + rpds-py==2026.9.1
#18 38.39  + sniffio==1.3.1
#18 38.39  + starlette==1.10.0
#18 38.39  + streamlit==1.68.0
#18 38.39  + tenacity==9.2.1
#18 38.39  + tokenizers==0.23.3
#18 38.39  + tqdm==4.70.2
#18 38.39  + truststore==0.10.5
#18 38.39  + typing-extensions==4.16.0
#18 38.39  + typing-inspection==0.4.5
#18 38.39  + tzdata==2026.6
#18 38.39  + urllib3==2.8.1
#18 38.39  + uuid-utils==1.3.0
#18 38.39  + uvicorn==0.58.0
#18 38.39  + watchdog==7.1.1
#18 38.39  + websockets==17.4
#18 38.39  + xlsxwriter==3.3.6
#18 38.39  + xxhash==4.1.0
#18 38.39  + zstandard==0.26.0
#18 DONE 38.5s

#19 [build 4/5] COPY src ./src
#19 DONE 0.3s

#20 [build 5/5] RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-default-groups
#20 0.325 Resolved 166 packages in 1ms
#20 0.328    Building annual-report-analyst @ file:///app
#20 1.590       Built annual-report-analyst @ file:///app
#20 1.591 Prepared 1 package in 1.26s
#20 1.592 Installed 1 package in 0.93ms
#20 1.762 Bytecode compiled 5269 files in 169ms
#20 1.762  + annual-report-analyst==0.1.0 (from file:///app)
#20 DONE 1.8s

#21 [app 1/5] COPY --from=build /venv /venv
#21 DONE 2.0s

#22 [app 2/5] COPY --chown=analyst src ./src
#22 DONE 0.4s

#23 [app 3/5] COPY --chown=analyst data/analyst.duckdb ./data/
#23 DONE 0.4s

#24 [app 4/5] COPY --chown=analyst data/pages ./data/pages/
#24 DONE 0.4s

#25 [app 5/5] COPY --from=reranker / ./models/ms-marco-minilm-l6/
#25 DONE 0.2s

#26 exporting to docker image format
#26 exporting layers
#26 exporting layers 16.5s done
#26 exporting manifest sha256:30854f3d3f6944c17d948fc904d04e03e11ffde00d4a5be3c21761c79b0e6155 done
#26 exporting config sha256:077c09359b9f131ad5a935f5f9a4a4e5ca47e24657b3f31bfe3006f973b6565a done
#26 sending tarball
#26 ...

#27 importing to docker
#27 loading layer 63443492622c 93B / 93B
#27 loading layer 0d2114ee942d 3.31kB / 3.31kB
#27 loading layer fb2dd5de2b7c 557.06kB / 228.53MB
#27 loading layer fb2dd5de2b7c 70.19MB / 228.53MB 2.1s
#27 loading layer fb2dd5de2b7c 156.53MB / 228.53MB 4.1s
#27 loading layer 99f0128b1094 32.77kB / 108.88kB
#27 loading layer 854ee7af19ad 98.30kB / 6.94MB
#27 loading layer 5a6998239de1 32.77kB / 1.16MB
#27 loading layer 0716c1bd41ec 163.84kB / 16.11MB
#27 loading layer 854ee7af19ad 6.94MB / 6.94MB 1.0s done
#27 loading layer 63443492622c 93B / 93B 7.0s done
#27 loading layer 0d2114ee942d 3.31kB / 3.31kB 7.0s done
#27 loading layer fb2dd5de2b7c 228.53MB / 228.53MB 7.0s done
#27 loading layer 99f0128b1094 108.88kB / 108.88kB 1.1s done
#27 loading layer 5a6998239de1 1.16MB / 1.16MB 0.8s done
#27 loading layer 0716c1bd41ec 16.11MB / 16.11MB 0.7s done
#27 DONE 7.0s

#26 exporting to docker image format
#26 sending tarball 8.2s done
#26 DONE 24.6s

#28 resolving provenance for metadata file
#28 DONE 0.0s
 Image annual-report-analyst-app Building 
 Image annual-report-analyst-app Built
--- app built: 92 s after the start
$ docker compose up --detach
Network fresh_default Creating 
 Volume fresh_models Creating 
 Volume fresh_models Created 
 Network fresh_default Created 
 Container fresh-ollama-1 Creating 
 Container fresh-ollama-1 Created 
 Container fresh-models-1 Creating 
 Container fresh-app-1 Creating 
 Container fresh-models-1 Created 
 Container fresh-app-1 Created 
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
--- page opens: 97 s after the start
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
15 min: Waiting for bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
15 min: Waiting for bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
16 min: Waiting for bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
16 min: Waiting for bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
17 min: Waiting for bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
17 min: Waiting for bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
18 min: Waiting for bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
18 min: Waiting for bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
The page can be used after 1126 s
Notice: qwen3:8b and bge-m3:latest: not completely on a GPU, so answers take much longer.
Question: What were MOL's total assets in 2025?
Status: Done in 46.4 s
Answer: MOL's total assets in 2025 were HUF 8,193,438 million (Total assets 2025, MOL annual report 2025, PDF page 199).
--- first answer: 1271 s after the start
$ docker compose --profile replay down --volumes
Container fresh-app-1 Stopping 
 Container fresh-models-1 Stopping 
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
 Network fresh_default Removing 
 Volume fresh_models Removing 
 Volume fresh_models Removed 
 Network fresh_default Removed
$ docker buildx rm --force fresh-start
fresh-start removed
$ docker images --quiet --no-trunc annual-report-analyst-app
sha256:077c09359b9f131ad5a935f5f9a4a4e5ca47e24657b3f31bfe3006f973b6565a
$ docker image tag sha256:95039bb2d62cc77f3a9ff57138328391351e7f832aac0d6f1d06efbb0ce72c81 annual-report-analyst-app

$ docker image rm sha256:077c09359b9f131ad5a935f5f9a4a4e5ca47e24657b3f31bfe3006f973b6565a
Deleted: sha256:077c09359b9f131ad5a935f5f9a4a4e5ca47e24657b3f31bfe3006f973b6565a
Deleted: sha256:237564c315c5320d62be6f0a4c4e688c41862b3023566e7ed51d8d73808f55f5
Deleted: sha256:4cc40af4a0082227fff6778b040a0259cfc5e340ad2d46244fc35e113f9cd57c
Deleted: sha256:2adc4bc63a3c5a917cc72b47010fb83260078b39e827cc4119f571dbfb49dcc6
Deleted: sha256:b4cb52fd4a72425ef1fefabfc9e1863f27af2c77110e5e95538c16255f94a7b5
Deleted: sha256:d4d1425d7492fde8367ad2d38e6b2cba024e2c3577ac876087bc5d0fb99fbeb4
Deleted: sha256:c7aae0f42d72f95db0292fd16122009ffc2736bff9703d59b8e1d1430ed41547
Deleted: sha256:ab5ef3cff7a23bc6a479243c8dc3d168e0d8fe34640e9aafadc97550042ab839
