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
$ git clone --quiet --depth 1 --branch m6-release https://github.com/BLaczkovics/annual-report-analyst.git /tmp/tmp38ofapm_/annual-report-analyst

$ docker buildx create --name fresh-start --driver docker-container
fresh-start
$ docker compose build --builder fresh-start replay
.41  + pyyaml==6.0.5
#18 37.41  + referencing==0.37.0
#18 37.41  + requests==2.34.2
#18 37.41  + requests-toolbelt==1.0.0
#18 37.41  + rpds-py==2026.9.1
#18 37.41  + sniffio==1.3.1
#18 37.41  + starlette==1.10.0
#18 37.41  + streamlit==1.68.0
#18 37.41  + tenacity==9.2.1
#18 37.41  + tokenizers==0.23.3
#18 37.41  + tqdm==4.70.2
#18 37.41  + truststore==0.10.5
#18 37.41  + typing-extensions==4.16.0
#18 37.41  + typing-inspection==0.4.5
#18 37.41  + tzdata==2026.6
#18 37.41  + urllib3==2.8.1
#18 37.41  + uuid-utils==1.3.0
#18 37.41  + uvicorn==0.58.0
#18 37.41  + watchdog==7.1.1
#18 37.41  + websockets==17.4
#18 37.41  + xlsxwriter==3.3.6
#18 37.41  + xxhash==4.1.0
#18 37.41  + zstandard==0.26.0
#18 DONE 37.5s

#19 [build 4/5] COPY src ./src
#19 DONE 0.1s

#20 [build 5/5] RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-default-groups
#20 0.150 Resolved 166 packages in 1ms
#20 0.153    Building annual-report-analyst @ file:///app
#20 1.418       Built annual-report-analyst @ file:///app
#20 1.419 Prepared 1 package in 1.26s
#20 1.420 Installed 1 package in 0.81ms
#20 1.634 Bytecode compiled 5269 files in 213ms
#20 1.634  + annual-report-analyst==0.1.0 (from file:///app)
#20 DONE 1.7s

#21 [app 1/5] COPY --from=build /venv /venv
#21 DONE 1.7s

#22 [app 2/5] COPY --chown=analyst src ./src
#22 DONE 0.4s

#23 [app 3/5] COPY --chown=analyst data/analyst.duckdb ./data/
#23 DONE 0.2s

#24 [app 4/5] COPY --chown=analyst data/pages ./data/pages/
#24 DONE 0.2s

#25 [app 5/5] COPY --from=reranker / ./models/ms-marco-minilm-l6/
#25 DONE 0.2s

#26 exporting to docker image format
#26 exporting layers
#26 exporting layers 16.2s done
#26 exporting manifest sha256:4df638c111d7fe8e9faef37f64c3d44c0ee1f03e22ba558e81034e26dc2ee874 done
#26 exporting config sha256:79884184f533dcc2c9854f059fa79e99f0bd34f3bd0cba89077ddc96dbd0ba06 done
#26 sending tarball
#26 ...

#27 importing to docker
#27 loading layer 46e77c9e6b58 93B / 93B
#27 loading layer 86666f57ced4 3.31kB / 3.31kB
#27 loading layer a0ab1de16049 557.06kB / 228.52MB
#27 loading layer a0ab1de16049 61.83MB / 228.52MB 2.0s
#27 loading layer a0ab1de16049 157.09MB / 228.52MB 4.1s
#27 loading layer ae4e5b417b0f 32.77kB / 108.87kB
#27 loading layer 322c5a2663d6 98.30kB / 6.94MB
#27 loading layer d154a0330d54 32.77kB / 1.16MB
#27 loading layer ed1a84ca6614 163.84kB / 16.11MB
#27 loading layer ae4e5b417b0f 108.87kB / 108.87kB 0.3s done
#27 loading layer 46e77c9e6b58 93B / 93B 6.1s done
#27 loading layer 86666f57ced4 3.31kB / 3.31kB 6.1s done
#27 loading layer a0ab1de16049 228.52MB / 228.52MB 6.1s done
#27 loading layer 322c5a2663d6 6.94MB / 6.94MB 0.2s done
#27 loading layer d154a0330d54 1.16MB / 1.16MB 0.2s done
#27 loading layer ed1a84ca6614 16.11MB / 16.11MB 0.1s done
#27 DONE 6.1s

#26 exporting to docker image format
#26 sending tarball 7.2s done
#26 DONE 23.4s

#28 resolving provenance for metadata file
#28 DONE 0.0s
 Image annual-report-analyst-app Building 
 Image annual-report-analyst-app Built
--- app built: 92 s after the start
$ docker compose up --detach replay
Network fresh_default Creating 
 Network fresh_default Created 
 Container fresh-replay-1 Creating 
 Container fresh-replay-1 Created 
 Container fresh-replay-1 Starting 
 Container fresh-replay-1 Started
replay: healthy
http://localhost:8502: 200
--- page opens: 95 s after the start
$ docker compose exec -T replay python -c (clicks the first example)
The page can be used after 1 s
Notice: Replay mode: answers are recorded, no model is running. Only the questions offered on this page can be answered. No published result comes from this mode.
Question: What were MOL's total assets in 2025?
Status: Recorded answer, replayed in 0.0 s
Answer: MOL's total assets in 2025 were HUF 8,193,438 million (Total assets 2025, MOL annual report 2025, PDF page 199).
--- first answer: 98 s after the start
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
sha256:79884184f533dcc2c9854f059fa79e99f0bd34f3bd0cba89077ddc96dbd0ba06
$ docker image tag sha256:95039bb2d62cc77f3a9ff57138328391351e7f832aac0d6f1d06efbb0ce72c81 annual-report-analyst-app

$ docker image rm sha256:79884184f533dcc2c9854f059fa79e99f0bd34f3bd0cba89077ddc96dbd0ba06
Deleted: sha256:79884184f533dcc2c9854f059fa79e99f0bd34f3bd0cba89077ddc96dbd0ba06
Deleted: sha256:0815bd35c59fd9e6501996d767a1f0b217750e7b3128054718d1d46334ea6ff2
Deleted: sha256:3d5e7453c59143ccd16a569d63ffc05cd3d21ab3886ef28b40ac8cae6114f7ce
Deleted: sha256:108adc5086dabae65abe85c52130021179812d3064fa51bed18ea2fd6534183a
Deleted: sha256:05190d0297f27f9a4dea8ba35826d72de051142ce510d1ca1ce7ccce1ad0a4e5
Deleted: sha256:f50b7b12b6db1932beb008ca5769a4ac40c3d7b52110b22aa3e3bd3f6df78585
Deleted: sha256:0be2bff81f0391c18a4d68e9d4e6b6a0ae1484a3c845c9a5cc48889a80ebb746
Deleted: sha256:9cbc6c91347eece0abf26e279c3810c753c908ba973f6bc3658f7cccda4de502
