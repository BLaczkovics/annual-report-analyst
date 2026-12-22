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
$ git clone --quiet --depth 1 --branch m6-release https://github.com/BLaczkovics/annual-report-analyst.git /tmp/tmpl5lrdmvx/annual-report-analyst

$ docker buildx create --name fresh-start --driver docker-container
fresh-start
$ docker compose build --builder fresh-start replay
 + requests==2.34.2
#18 28.64  + requests-toolbelt==1.0.0
#18 28.64  + rpds-py==2026.9.1
#18 28.64  + sniffio==1.3.1
#18 28.64  + starlette==1.10.0
#18 28.64  + streamlit==1.68.0
#18 28.64  + tenacity==9.2.1
#18 28.64  + tokenizers==0.23.3
#18 28.64  + tqdm==4.70.2
#18 28.64  + truststore==0.10.5
#18 28.64  + typing-extensions==4.16.0
#18 28.64  + typing-inspection==0.4.5
#18 28.64  + tzdata==2026.6
#18 28.64  + urllib3==2.8.1
#18 28.64  + uuid-utils==1.3.0
#18 28.64  + uvicorn==0.58.0
#18 28.64  + watchdog==7.1.1
#18 28.64  + websockets==17.4
#18 28.64  + xlsxwriter==3.3.6
#18 28.64  + xxhash==4.1.0
#18 28.64  + zstandard==0.26.0
#18 DONE 29.0s

#19 [build 4/5] COPY src ./src
#19 DONE 0.1s

#20 [build 5/5] RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-default-groups
#20 0.201 Resolved 166 packages in 1ms
#20 0.204    Building annual-report-analyst @ file:///app
#20 2.390       Built annual-report-analyst @ file:///app
#20 2.392 Prepared 1 package in 2.18s
#20 2.393 Installed 1 package in 1ms
#20 2.610 Bytecode compiled 5269 files in 216ms
#20 2.610  + annual-report-analyst==0.1.0 (from file:///app)
#20 DONE 2.7s

#21 [app 1/5] COPY --from=build /venv /venv
#21 DONE 3.6s

#22 [app 2/5] COPY --chown=analyst src ./src
#22 DONE 0.2s

#23 [app 3/5] COPY --chown=analyst data/analyst.duckdb ./data/
#23 DONE 0.2s

#24 [app 4/5] COPY --chown=analyst data/pages ./data/pages/
#24 DONE 0.2s

#25 [app 5/5] COPY --from=reranker / ./models/ms-marco-minilm-l6/
#25 DONE 0.2s

#26 exporting to docker image format
#26 exporting layers
#26 exporting layers 16.8s done
#26 exporting manifest sha256:99fa7ed314e0e61e1cee431aa65aa4f36aa16bddb090c930cacaa735ed200755 0.0s done
#26 exporting config sha256:f57bd5bbba1c20bdd5e20a395bf5b2e5d05b4a5cd376b18770a641bef6adec4d 0.0s done
#26 sending tarball
#26 ...

#27 importing to docker
#27 loading layer d8f91440e6d9 93B / 93B
#27 loading layer 63854572d291 3.31kB / 3.31kB
#27 loading layer 91bba9a4f1db 557.06kB / 228.53MB
#27 loading layer 91bba9a4f1db 47.91MB / 228.53MB 2.2s
#27 loading layer 91bba9a4f1db 114.20MB / 228.53MB 4.2s
#27 loading layer 91bba9a4f1db 195.53MB / 228.53MB 6.3s
#27 loading layer 976e0b5ef970 32.77kB / 108.11kB
#27 loading layer bbbb1eb70276 98.30kB / 6.94MB
#27 loading layer 63c79d98eebf 32.77kB / 1.16MB
#27 loading layer a0cdaffba4de 163.84kB / 16.11MB
#27 loading layer d8f91440e6d9 93B / 93B 8.7s done
#27 loading layer 63854572d291 3.31kB / 3.31kB 8.6s done
#27 loading layer 91bba9a4f1db 228.53MB / 228.53MB 8.5s done
#27 loading layer 976e0b5ef970 108.11kB / 108.11kB 0.4s done
#27 loading layer bbbb1eb70276 6.94MB / 6.94MB 0.3s done
#27 loading layer 63c79d98eebf 1.16MB / 1.16MB 0.2s done
#27 loading layer a0cdaffba4de 16.11MB / 16.11MB 0.2s done
#27 DONE 8.7s

#26 exporting to docker image format
#26 sending tarball 10.3s done
#26 DONE 27.1s

#28 resolving provenance for metadata file
#28 DONE 0.0s
 Image annual-report-analyst-app Building 
 Image annual-report-analyst-app Built
--- app built: 89 s after the start
$ docker compose up --detach replay
Network fresh_default Creating 
 Network fresh_default Created 
 Container fresh-replay-1 Creating 
 Container fresh-replay-1 Created 
 Container fresh-replay-1 Starting 
 Container fresh-replay-1 Started
replay: healthy
http://localhost:8502: 200
--- page opens: 92 s after the start
$ docker compose exec -T replay python -c (clicks the first example)
The page can be used after 1 s
Notice: Replay mode: answers are recorded, no model is running. Only the questions offered on this page can be answered. No published result comes from this mode.
Question: What were MOL's total assets in 2025?
Status: Recorded answer, replayed in 0.0 s
Answer: MOL's total assets in 2025 were HUF 8,193,438 million (Total assets 2025, MOL annual report 2025, PDF page 199).
--- first answer: 94 s after the start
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
sha256:f57bd5bbba1c20bdd5e20a395bf5b2e5d05b4a5cd376b18770a641bef6adec4d
$ docker image tag sha256:7efab811d67132c61d6dcdd8180bec3b69a914210380cb53ce8967f81d6a5e31 annual-report-analyst-app

$ docker image rm sha256:f57bd5bbba1c20bdd5e20a395bf5b2e5d05b4a5cd376b18770a641bef6adec4d
Deleted: sha256:f57bd5bbba1c20bdd5e20a395bf5b2e5d05b4a5cd376b18770a641bef6adec4d
