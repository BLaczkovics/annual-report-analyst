$ docker images --format {{.Repository}} {{.Size}}
annual-report-analyst-app 873MB
annual-report-analyst-ingest 2.47GB
<none> 873MB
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
sha256:e478ba265259ebe3dad8687f296f389f89c98cc6bac2dfec55f74540407b1337
$ git clone --quiet --depth 1 --branch spreadsheet-preview https://github.com/BLaczkovics/annual-report-analyst.git /tmp/tmp5afioa2k/annual-report-analyst

$ docker buildx create --name fresh-start --driver docker-container
fresh-start
$ docker compose build --builder fresh-start replay
aml==6.0.5
#16 26.34  + referencing==0.37.0
#16 26.34  + requests==2.34.2
#16 26.34  + requests-toolbelt==1.0.0
#16 26.34  + rpds-py==2026.9.1
#16 26.34  + sniffio==1.3.1
#16 26.34  + starlette==1.10.0
#16 26.34  + streamlit==1.68.0
#16 26.34  + tenacity==9.2.1
#16 26.34  + tokenizers==0.23.3
#16 26.34  + tqdm==4.70.2
#16 26.34  + truststore==0.10.5
#16 26.34  + typing-extensions==4.16.0
#16 26.34  + typing-inspection==0.4.5
#16 26.34  + tzdata==2026.6
#16 26.34  + urllib3==2.8.1
#16 26.34  + uuid-utils==1.3.0
#16 26.34  + uvicorn==0.58.0
#16 26.34  + watchdog==7.1.1
#16 26.34  + websockets==17.4
#16 26.34  + xlsxwriter==3.3.6
#16 26.34  + xxhash==4.1.0
#16 26.34  + zstandard==0.26.0
#16 DONE 27.2s

#19 [build 4/5] COPY src ./src
#19 DONE 0.1s

#20 [build 5/5] RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-default-groups
#20 0.169 Resolved 166 packages in 1ms
#20 0.172    Building annual-report-analyst @ file:///app
#20 1.504       Built annual-report-analyst @ file:///app
#20 1.505 Prepared 1 package in 1.33s
#20 1.506 Installed 1 package in 0.88ms
#20 1.706 Bytecode compiled 5269 files in 199ms
#20 1.706  + annual-report-analyst==1.1.0 (from file:///app)
#20 DONE 1.8s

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
#26 exporting layers 16.9s done
#26 exporting manifest sha256:ba7a7aa43841bd55d24fef5a6015c055ec81ef2d5b327630083505a5e11283ce 0.0s done
#26 exporting config sha256:cf1b9912ece5e0e6ddfb73c6a95150c4da3b5c37eb01d883736c51d4b4e52270 0.0s done
#26 sending tarball
#26 ...

#27 importing to docker
#27 loading layer d2b615a251c6 93B / 93B
#27 loading layer 62df958ea05d 3.31kB / 3.31kB
#27 loading layer 37853aa4b63d 557.06kB / 228.53MB
#27 loading layer 37853aa4b63d 61.83MB / 228.53MB 2.1s
#27 loading layer 37853aa4b63d 147.62MB / 228.53MB 4.1s
#27 loading layer 728bbf5f26c9 32.77kB / 110.04kB
#27 loading layer a8d63a4fbcf7 98.30kB / 6.94MB
#27 loading layer 1ad4c2e3a54a 32.77kB / 1.16MB
#27 loading layer f77f5811cf74 163.84kB / 16.11MB
#27 loading layer 1ad4c2e3a54a 1.16MB / 1.16MB 0.3s done
#27 loading layer d2b615a251c6 93B / 93B 6.7s done
#27 loading layer 62df958ea05d 3.31kB / 3.31kB 6.7s done
#27 loading layer 37853aa4b63d 228.53MB / 228.53MB 6.6s done
#27 loading layer 728bbf5f26c9 110.04kB / 110.04kB 0.4s done
#27 loading layer a8d63a4fbcf7 6.94MB / 6.94MB 0.4s done
#27 loading layer f77f5811cf74 16.11MB / 16.11MB 0.2s done
#27 DONE 6.7s

#26 exporting to docker image format
#26 sending tarball 7.8s done
#26 DONE 24.8s

#28 resolving provenance for metadata file
#28 DONE 0.0s
 Image annual-report-analyst-app Building 
 Image annual-report-analyst-app Built
--- app built: 84 s after the start
$ docker compose up --detach replay
Network fresh_default Creating 
 Network fresh_default Created 
 Container fresh-replay-1 Creating 
 Container fresh-replay-1 Created 
 Container fresh-replay-1 Starting 
 Container fresh-replay-1 Started
replay: healthy
http://localhost:8502: 200
--- page opens: 87 s after the start
$ docker compose exec -T replay python -c (clicks the first example)
The page can be used after 3 s
Notice: Replay mode: answers are recorded, no model is running. Only the questions offered on this page can be answered. No published result comes from this mode.
Question: What were MOL's total assets in 2025?
Status: Recorded answer, replayed in 0.0 s
Answer: MOL's total assets in 2025 were HUF 8,193,438 million (Total assets 2025, MOL annual report 2025, PDF page 199).
--- first answer: 92 s after the start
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
sha256:cf1b9912ece5e0e6ddfb73c6a95150c4da3b5c37eb01d883736c51d4b4e52270
$ docker image tag sha256:e478ba265259ebe3dad8687f296f389f89c98cc6bac2dfec55f74540407b1337 annual-report-analyst-app

$ docker image rm sha256:cf1b9912ece5e0e6ddfb73c6a95150c4da3b5c37eb01d883736c51d4b4e52270
Deleted: sha256:cf1b9912ece5e0e6ddfb73c6a95150c4da3b5c37eb01d883736c51d4b4e52270
Deleted: sha256:ee20ef55d74b36c6b5c1bf4bcb55bf278d971b8cbfd55a50678e3aaf09e0a9c2
Deleted: sha256:4b929eff6d05d30b4aa7df414c3623fc34d89f1349f3e345b66dc44a2b720aaf
Deleted: sha256:e908d47cecf539c1841cbf2ef3e36d518b5d703b9791afdb369ea2137e0c5a4b
Deleted: sha256:2ba92f240fe466d2e6f31dd873462c6d5f0ab53f388113f3aba1ee82b1f7c46a
Deleted: sha256:c923dd3d7e1906e4b98d886909ffb03decdffc090e64d43497d03a0c3a95d408
Deleted: sha256:5392f28d45f6e37a2b566d416f1d1e92c0154d4799fa897437b0e0acfaca70ed
Deleted: sha256:7e306b9d4858057e6ee1c4d573ed292b892db86a07150eac507329cde3be7ee0
