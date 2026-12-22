$ docker images --format {{.Repository}} {{.Size}}
strict-new 873MB
strict-old 873MB
annual-report-analyst-app 873MB
annual-report-analyst-evaluate 2.53GB
<none> 873MB
annual-report-analyst-ingest 2.47GB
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
$ git clone --quiet --depth 1 --branch m6-release https://github.com/BLaczkovics/annual-report-analyst.git /tmp/tmpjwu249gi/annual-report-analyst

$ docker buildx create --name fresh-start --driver docker-container
fresh-start
$ docker compose build --builder fresh-start app
  + requests==2.34.2
#18 29.74  + requests-toolbelt==1.0.0
#18 29.74  + rpds-py==2026.9.1
#18 29.74  + sniffio==1.3.1
#18 29.74  + starlette==1.10.0
#18 29.74  + streamlit==1.68.0
#18 29.74  + tenacity==9.2.1
#18 29.74  + tokenizers==0.23.3
#18 29.74  + tqdm==4.70.2
#18 29.74  + truststore==0.10.5
#18 29.74  + typing-extensions==4.16.0
#18 29.74  + typing-inspection==0.4.5
#18 29.74  + tzdata==2026.6
#18 29.74  + urllib3==2.8.1
#18 29.74  + uuid-utils==1.3.0
#18 29.74  + uvicorn==0.58.0
#18 29.74  + watchdog==7.1.1
#18 29.74  + websockets==17.4
#18 29.74  + xlsxwriter==3.3.6
#18 29.74  + xxhash==4.1.0
#18 29.74  + zstandard==0.26.0
#18 DONE 30.0s

#19 [build 4/5] COPY src ./src
#19 DONE 0.2s

#20 [build 5/5] RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-default-groups
#20 0.246 Resolved 166 packages in 1ms
#20 0.249    Building annual-report-analyst @ file:///app
#20 1.977       Built annual-report-analyst @ file:///app
#20 1.979 Prepared 1 package in 1.73s
#20 1.981 Installed 1 package in 2ms
#20 2.218 Bytecode compiled 5269 files in 237ms
#20 2.218  + annual-report-analyst==0.1.0 (from file:///app)
#20 DONE 2.3s

#21 [app 1/5] COPY --from=build /venv /venv
#21 DONE 1.4s

#22 [app 2/5] COPY --chown=analyst src ./src
#22 DONE 1.2s

#23 [app 3/5] COPY --chown=analyst data/analyst.duckdb ./data/
#23 DONE 0.5s

#24 [app 4/5] COPY --chown=analyst data/pages ./data/pages/
#24 DONE 0.3s

#25 [app 5/5] COPY --from=reranker / ./models/ms-marco-minilm-l6/
#25 DONE 0.3s

#26 exporting to docker image format
#26 exporting layers
#26 exporting layers 17.6s done
#26 exporting manifest sha256:da251e16bbf5253d1871d0a090480133cc27a2e3ef3dd8586556fb4e13efb98a 0.1s done
#26 exporting config sha256:898022be177e84ef29b03113931cb7975ea71e45422bbe25a49284e7e468a2aa 0.1s done
#26 sending tarball
#26 ...

#27 importing to docker
#27 loading layer bb17ac678889 93B / 93B
#27 loading layer 691c7558903e 3.31kB / 3.31kB
#27 loading layer f3663e2d6a6a 557.06kB / 228.53MB
#27 loading layer f3663e2d6a6a 61.28MB / 228.53MB 2.1s
#27 loading layer f3663e2d6a6a 136.48MB / 228.53MB 4.1s
#27 loading layer f3663e2d6a6a 203.88MB / 228.53MB 6.2s
#27 loading layer caa9f1d45b72 32.77kB / 108.11kB
#27 loading layer 177de81ee301 98.30kB / 6.94MB
#27 loading layer efba573d2dd1 32.77kB / 1.16MB
#27 loading layer dce64014b420 163.84kB / 16.11MB
#27 loading layer caa9f1d45b72 108.11kB / 108.11kB 0.4s done
#27 loading layer bb17ac678889 93B / 93B 7.9s done
#27 loading layer 691c7558903e 3.31kB / 3.31kB 7.8s done
#27 loading layer f3663e2d6a6a 228.53MB / 228.53MB 7.8s done
#27 loading layer 177de81ee301 6.94MB / 6.94MB 0.3s done
#27 loading layer efba573d2dd1 1.16MB / 1.16MB 0.2s done
#27 loading layer dce64014b420 16.11MB / 16.11MB 0.2s done
#27 DONE 7.9s

#26 exporting to docker image format
#26 sending tarball 9.5s done
#26 DONE 27.2s

#28 resolving provenance for metadata file
#28 DONE 0.0s
 Image annual-report-analyst-app Building 
 Image annual-report-analyst-app Built
--- app built: 92 s after the start
$ docker compose up --detach
B
 817341770abf Extracting 2.676GB
 817341770abf Extracting 2.676GB
 817341770abf Extracting 2.698GB
 817341770abf Extracting 2.698GB
 817341770abf Extracting 2.721GB
 817341770abf Extracting 2.721GB
 817341770abf Extracting 2.743GB
 817341770abf Extracting 2.743GB
 817341770abf Extracting 2.764GB
 817341770abf Extracting 2.764GB
 817341770abf Extracting 2.788GB
 817341770abf Extracting 2.788GB
 817341770abf Extracting 2.808GB
 817341770abf Extracting 2.808GB
 817341770abf Extracting 2.838GB
 817341770abf Extracting 2.838GB
 817341770abf Extracting 2.865GB
 817341770abf Extracting 2.865GB
 817341770abf Extracting 2.896GB
 817341770abf Extracting 2.896GB
 817341770abf Extracting 2.911GB
 817341770abf Extracting 2.911GB
 817341770abf Extracting 2.928GB
 817341770abf Extracting 2.928GB
 817341770abf Extracting 2.959GB
 817341770abf Extracting 2.959GB
 817341770abf Extracting 2.989GB
 817341770abf Extracting 2.989GB
 817341770abf Extracting 3.02GB
 817341770abf Extracting 3.02GB
 817341770abf Extracting 3.048GB
 817341770abf Extracting 3.048GB
 817341770abf Extracting 3.062GB
 817341770abf Extracting 3.062GB
 817341770abf Extracting 3.067GB
 817341770abf Extracting 3.067GB
 817341770abf Extracting 3.087GB
 817341770abf Extracting 3.087GB
 817341770abf Extracting 3.111GB
 817341770abf Extracting 3.111GB
 817341770abf Extracting 3.133GB
 817341770abf Extracting 3.133GB
 817341770abf Extracting 3.157GB
 817341770abf Extracting 3.157GB
 817341770abf Extracting 3.171GB
 817341770abf Extracting 3.171GB
 817341770abf Extracting 3.195GB
 817341770abf Extracting 3.195GB
 817341770abf Extracting 3.222GB
 817341770abf Extracting 3.222GB
 817341770abf Extracting 3.251GB
 817341770abf Extracting 3.251GB
 817341770abf Extracting 3.278GB
 817341770abf Extracting 3.278GB
 817341770abf Extracting 3.306GB
 817341770abf Extracting 3.306GB
 817341770abf Extracting 3.332GB
 817341770abf Extracting 3.332GB
 817341770abf Extracting 3.359GB
 817341770abf Extracting 3.359GB
 817341770abf Extracting 3.369GB
 817341770abf Extracting 3.369GB
 817341770abf Extracting 3.377GB
 817341770abf Extracting 3.377GB
 817341770abf Pull complete 0B
 817341770abf Pull complete 0B
 Image ollama/ollama:0.40.23@sha256:fd07cd63f1f4bd2243d7d85d1b1b0ab89404ce29f21ad87128bf5e75426c93d8 Pulled 
 Image ollama/ollama:0.40.23@sha256:fd07cd63f1f4bd2243d7d85d1b1b0ab89404ce29f21ad87128bf5e75426c93d8 Pulled 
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
--- page opens: 490 s after the start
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
9 min: Waiting for bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
10 min: Waiting for bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
10 min: Waiting for bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
11 min: Waiting for bge-m3:latest. The first start downloads 6.4 GB; `docker compose logs -f models` shows how far it is.
The page can be used after 671 s
Notice: qwen3:8b and bge-m3:latest: not completely on a GPU, so answers take much longer.
Question: What were MOL's total assets in 2025?
Status: Done in 46.4 s
Answer: MOL's total assets in 2025 were HUF 8,193,438 million (Total assets 2025, MOL annual report 2025, PDF page 199).
--- first answer: 1209 s after the start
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
 Volume fresh_models Removed 
 Network fresh_default Removed
$ docker buildx rm --force fresh-start
fresh-start removed
$ docker images --quiet --no-trunc annual-report-analyst-app
sha256:898022be177e84ef29b03113931cb7975ea71e45422bbe25a49284e7e468a2aa
$ docker image tag sha256:7efab811d67132c61d6dcdd8180bec3b69a914210380cb53ce8967f81d6a5e31 annual-report-analyst-app

$ docker image rm sha256:898022be177e84ef29b03113931cb7975ea71e45422bbe25a49284e7e468a2aa
Deleted: sha256:898022be177e84ef29b03113931cb7975ea71e45422bbe25a49284e7e468a2aa
Deleted: sha256:800001d91423145a58eb8e7c61777b83ca033f96645f7d63b542621cfffab9cb
Deleted: sha256:58535c7c4bd2776ca990bf7e256e06e381d9e1f278d3a1c9c1c40c0573aed254
Deleted: sha256:e072609d644070c4b0032ae2908289e102e5f7681938f890119378299669826a
Deleted: sha256:91f01c9f76e7d53914483b02fa818867f5c1638cbc7e5ef1d639fbca949d7a78
Deleted: sha256:867f1ad8e68bfad7bdcd693060bde38cd6f9202fff16e03fed7f3f4da21467f3
Deleted: sha256:396cc463ee122f2dfcd1b4fbd08fdd17861b983d54f639f381096f1f3344cb5f
Deleted: sha256:677b43447b752fa70147af3437d87d7c3f48c35cf45a63ddbb5312d8d7975115
