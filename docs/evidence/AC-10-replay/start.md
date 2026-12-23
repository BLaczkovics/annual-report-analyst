$ docker images --format {{.Repository}} {{.Size}}
annual-report-analyst-app 873MB
<none> 873MB
<none> 873MB
annual-report-analyst-ingest 2.47GB
<none> 873MB
annual-report-analyst-evaluate 2.53GB
ollama/ollama 5.13GB
ubuntu 78.2MB
moby/buildkit 248MB
$ docker ps --all --format {{.Names}}
annual-report-analyst-models-1
annual-report-analyst-app-1
annual-report-analyst-ollama-1
annual-report-analyst-replay-1
$ docker volume ls --quiet
annual-report-analyst_ingest-cache
annual-report-analyst_models
$ docker images --quiet --no-trunc annual-report-analyst-app
sha256:9ee88e2b58db6e1d7ee293205b44d27b5c4818bb70116e942b1325af301885ea
$ git clone --quiet --depth 1 --branch m7-update https://github.com/BLaczkovics/annual-report-analyst.git /tmp/tmp8tw_ho0s/annual-report-analyst

$ docker buildx create --name fresh-start --driver docker-container
fresh-start
$ docker compose build --builder fresh-start replay
aml==6.0.5
#18 23.98  + referencing==0.37.0
#18 23.98  + requests==2.34.2
#18 23.98  + requests-toolbelt==1.0.0
#18 23.98  + rpds-py==2026.9.1
#18 23.98  + sniffio==1.3.1
#18 23.98  + starlette==1.10.0
#18 23.98  + streamlit==1.68.0
#18 23.98  + tenacity==9.2.1
#18 23.98  + tokenizers==0.23.3
#18 23.98  + tqdm==4.70.2
#18 23.98  + truststore==0.10.5
#18 23.98  + typing-extensions==4.16.0
#18 23.98  + typing-inspection==0.4.5
#18 23.98  + tzdata==2026.6
#18 23.98  + urllib3==2.8.1
#18 23.98  + uuid-utils==1.3.0
#18 23.98  + uvicorn==0.58.0
#18 23.98  + watchdog==7.1.1
#18 23.98  + websockets==17.4
#18 23.98  + xlsxwriter==3.3.6
#18 23.98  + xxhash==4.1.0
#18 23.98  + zstandard==0.26.0
#18 DONE 24.8s

#19 [build 4/5] COPY src ./src
#19 DONE 0.3s

#20 [build 5/5] RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-default-groups
#20 0.348 Resolved 166 packages in 1ms
#20 0.351    Building annual-report-analyst @ file:///app
#20 1.405       Built annual-report-analyst @ file:///app
#20 1.406 Prepared 1 package in 1.05s
#20 1.407 Installed 1 package in 0.73ms
#20 1.597 Bytecode compiled 5269 files in 189ms
#20 1.597  + annual-report-analyst==1.1.0 (from file:///app)
#20 DONE 1.7s

#21 [app 1/5] COPY --from=build /venv /venv
#21 DONE 2.7s

#22 [app 2/5] COPY --chown=analyst src ./src
#22 DONE 0.4s

#23 [app 3/5] COPY --chown=analyst data/analyst.duckdb ./data/
#23 DONE 0.4s

#24 [app 4/5] COPY --chown=analyst data/pages ./data/pages/
#24 DONE 0.3s

#25 [app 5/5] COPY --from=reranker / ./models/ms-marco-minilm-l6/
#25 DONE 0.3s

#26 exporting to docker image format
#26 exporting layers
#26 exporting layers 16.6s done
#26 exporting manifest sha256:f6dd3637dd57514df7c3cc3904cd640e7c20b396968ebb0c0d9f2505622bde80 0.0s done
#26 exporting config sha256:2d6e30eb35fcc04fce80c98bb25a870aa693aa537d94fc5f92cb8dda6b223a25 0.0s done
#26 sending tarball
#26 ...

#27 importing to docker
#27 loading layer b87349de55b0 93B / 93B
#27 loading layer 11fc285b45c1 3.31kB / 3.31kB
#27 loading layer cbcd34bcef0d 557.06kB / 228.52MB
#27 loading layer cbcd34bcef0d 59.60MB / 228.52MB 2.0s
#27 loading layer cbcd34bcef0d 150.96MB / 228.52MB 4.1s
#27 loading layer cc3cfd983d02 32.77kB / 125.61kB
#27 loading layer 13a20cf96b83 98.30kB / 6.94MB
#27 loading layer b6c59fc51684 32.77kB / 1.16MB
#27 loading layer c6d1746b8c7f 163.84kB / 16.11MB
#27 loading layer b87349de55b0 93B / 93B 7.1s done
#27 loading layer 11fc285b45c1 3.31kB / 3.31kB 7.0s done
#27 loading layer cbcd34bcef0d 228.52MB / 228.52MB 7.0s done
#27 loading layer cc3cfd983d02 125.61kB / 125.61kB 0.9s done
#27 loading layer 13a20cf96b83 6.94MB / 6.94MB 0.8s done
#27 loading layer b6c59fc51684 1.16MB / 1.16MB 0.5s done
#27 loading layer c6d1746b8c7f 16.11MB / 16.11MB 0.2s done
#27 DONE 7.1s

#26 exporting to docker image format
#26 sending tarball 8.2s done
#26 DONE 24.9s

#28 resolving provenance for metadata file
#28 DONE 0.0s
 Image annual-report-analyst-app Building 
 Image annual-report-analyst-app Built
--- app built: 78 s after the start
$ docker compose up --detach replay
Network fresh_default Creating 
 Network fresh_default Created 
 Container fresh-replay-1 Creating 
 Container fresh-replay-1 Created 
 Container fresh-replay-1 Starting 
 Container fresh-replay-1 Started
replay: healthy
http://localhost:8502: 200
--- page opens: 81 s after the start
$ docker compose exec -T replay python -c (clicks the first example)
The page can be used after 1 s
Notice: Replay mode: answers are recorded, no model is running. Only the questions offered on this page can be answered. No published result comes from this mode.
Question: What were MOL's total assets in 2025?
Status: Recorded answer, replayed in 0.0 s
Answer: MOL's total assets in 2025 were HUF 8,193,438 million (Total assets 2025, MOL annual report 2025, PDF page 199).
--- first answer: 84 s after the start
$ docker compose --profile replay down --volumes
Container fresh-replay-1 Stopping 
 Container fresh-replay-1 Stopped 
 Container fresh-replay-1 Removing 
 Container fresh-replay-1 Removed 
 Network fresh_default Removing 
 Network fresh_default Removed
$ docker buildx rm --force fresh-start
fresh-start removed
$ docker images --quiet --no-trunc annual-report-analyst-app
sha256:2d6e30eb35fcc04fce80c98bb25a870aa693aa537d94fc5f92cb8dda6b223a25
$ docker image tag sha256:9ee88e2b58db6e1d7ee293205b44d27b5c4818bb70116e942b1325af301885ea annual-report-analyst-app

$ docker image rm sha256:2d6e30eb35fcc04fce80c98bb25a870aa693aa537d94fc5f92cb8dda6b223a25
Deleted: sha256:2d6e30eb35fcc04fce80c98bb25a870aa693aa537d94fc5f92cb8dda6b223a25
Deleted: sha256:66fdde7bda414827283b66f0f3b00f52191af20e02025190c45f5999f313a7f5
Deleted: sha256:fb77a20bd64d89596e373135044afee0874e3d32a21b0f7a6e45cb5736b2f26b
Deleted: sha256:34f78410629b7080aa9c4d873be44190651444e5b7e7b1a7563b7715d505b491
Deleted: sha256:9746a71867026845ef890276a48c7ead156e745c55ccaf2363684a07d8b4a089
Deleted: sha256:949be14206ce1a40eb90d7709ff5c38a591a8c7c595cacec2641ae72e43f0208
Deleted: sha256:f43e06729ce3b9f84a3686a5c3a78194e02913696bd2dc41867b6d0cd889fcce
Deleted: sha256:82883b3db69278f1a3c8c2ea348b2e2ff6d0764cbe926bfc550e1fd714b27a12
