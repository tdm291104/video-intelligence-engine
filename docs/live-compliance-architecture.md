# BX-T4 — Live Compliance Alerting Architecture (Proposal)

> Reference document — not yet implemented. Describes a direction for extending
> the current batch pipeline (`docs/technical-overview.md`) into real-time
> violation alerting for livestreams.

## 1. Requirements

**Functional:**
- Ingest a live stream (RTMP/HLS) from one or more concurrent livestream sessions
- Continuously cut rolling ~30s chunks with 5s overlap (without waiting for the video to end)
- Run Seed 2.0 per chunk → `seed_output` (transcript, host_claims, compliance_flags, ...)
- Cross-check the rule engine (`temporal_query`/VN-001..ID-002) against a rolling buffer
- Fire alerts by severity (HIGH → immediate to moderators, MEDIUM/LOW → dashboard)
- Still build ChromaDB/BM25/SKU timeline/energy curve as in batch mode for later review

**Non-functional:**
- Latency target: preliminary alert ~45-65s, confirmed alert ~60-75s (soft real-time)
- Throughput: must keep up with stream rate — backlog must not grow unbounded over time
- Resilience: Seed API timeouts/errors must not block the whole pipeline
- Cost: control the number of Seed calls per hour per stream
- Multi-stream: scales with the number of concurrent live sessions

## 2. Estimated end-to-end latency

| Step | Estimated latency | Reason |
|---|---|---|
| Wait for a full chunk | +30s (`CHUNK_DURATION_SEC`) | Can't analyze a segment that hasn't finished recording — a hard floor |
| ffmpeg extract chunk + keyframes | +1-2s | `-c copy`, so it's fast |
| Base64 encode + upload to Seed API | +1-3s | A 30s chunk is ~3-8MB → base64 is ~4-11MB |
| Seed 2.0 video inference | +10-30s (not yet benchmarked) | Needs real measurement against BytePlus ModelArk |
| Retry on error | +0..+14s | Should be reduced on the live path (see ADR-2) |
| Compliance window ±5-10s | +5-10s | `temporal_query()` needs the "future" chunk within the window |

**Total: ~45-75s** from when a claim is spoken live to when an alert fires.

## 3. Overview architecture

```mermaid
flowchart TD
    LIVE["📡 Live stream\n(RTMP/HLS)"]

    subgraph INGEST["Ingest Worker (1 per stream)"]
        SEG["ffmpeg segmenter\nsegment_time=25s\n-c copy"]
        STITCH["Chunk Stitcher\njoin last 5s of segment N-1\n+ segment N → 30s chunk"]
        KF["ffmpeg extract\n3 keyframes"]
        SEG --> STITCH --> KF
    end

    subgraph QUEUE["Chunk Queue (Redis Streams)"]
        Q[("stream:{id}:chunks")]
    end

    subgraph WORKERS["Seed Analysis Worker Pool (N workers, autoscale)"]
        W1["_call_seed_api()\n(reuse pipeline/indexer.py)"]
        NORM["_normalize_emotion()\nlanguage-consistent prompt"]
        W1 --> NORM
    end

    subgraph STORE["Rolling State (Redis)"]
        RB[("rolling_buffer:{stream_id}\nlast ~4 chunks, TTL=120s")]
        FULL[("index_{stream_id}.jsonl\n(append-only, for ChromaDB/BM25 later)")]
    end

    subgraph COMPLY["Compliance Engine (per stream)"]
        FAST["Fast path:\ncheck compliance_flags\nof the latest chunk"]
        CONFIRM["Confirm path:\ntemporal_query() one-sided\non rolling_buffer"]
    end

    subgraph ALERT["Alert Dispatcher"]
        DEDUP["Dedup (chunk_id, rule_id)\n(reuse run_compliance_check logic)"]
        HIGH["HIGH → webhook/push\nimmediately to moderators"]
        LOWMED["MEDIUM/LOW → dashboard queue"]
        DEDUP --> HIGH & LOWMED
    end

    DASH["📊 Dashboard\nenergy_curve / sku_timeline\n/ violation feed"]

    LIVE --> SEG
    KF --> Q
    Q --> W1
    NORM --> RB
    NORM --> FULL
    RB --> FAST & CONFIRM
    FAST -->|preliminary alert| DEDUP
    CONFIRM -->|confirmed alert| DEDUP
    FULL --> DASH
    RB --> DASH
```

## 4. Key decisions (short ADRs)

### ADR-1: Drop PySceneDetect from the live path, use fixed segment+stitch
- **Context**: `detect_scenes()` requires a complete, seekable file — it cannot run on a stream that's still being recorded.
- **Decision**: The ingest worker uses `ffmpeg -f segment -segment_time 25 -c copy` to produce consecutive 25s segments; the Stitcher joins `[last 5s of segment N-1] + [segment N]` → a 30s chunk with 5s overlap, matching the current config (`CHUNK_DURATION_SEC=30`, `OVERLAP_SEC=5`).
- **Trade-off**: Loses scene-change-based cutting while live; `PySceneDetect` can be re-run post-stream on the recorded VOD to produce a more accurate index for later Q&A.

### ADR-2: Queue-based worker pool — don't call Seed synchronously in ingest
- **Context**: Seed API latency (~10-30s) exceeds the 25s step → sequential processing causes unbounded backlog growth.
- **Decision**: Ingest only pushes chunks onto a Redis Stream; a worker pool (N = `ceil(p95_seed_latency / 25s)`, e.g. ~2 workers if p95=30s) pulls and calls Seed in parallel.
- **Trade-off**: Adds a Redis dependency, but decouples ingest from analysis → ingest is never blocked.

### ADR-3: Two-tier compliance signal (fast `compliance_flags` + confirmed `temporal_query`)
- **Context**: Seed already attaches `compliance_flags` (e.g. `"possible_unverified_claim"`) directly in `seed_output` per chunk — no need to wait for the window.
- **Decision**:
  - **Fast path** (~45-65s): when a new chunk arrives, if `compliance_flags` is non-empty → fire a "preliminary alert" immediately, severity defaults to MEDIUM.
  - **Confirm path** (~60-75s): once enough chunks are in `rolling_buffer` to cover `window_sec`, run `run_compliance_check()` as before (against `compliance_rules.json`) → a rule match becomes "confirmed" (with the rule's severity); if a fast-path alert isn't confirmed, auto-downgrade/dismiss it.
- **Trade-off**: The fast path can produce false positives — the UI must clearly label "preliminary" vs. "confirmed" so moderators aren't alarmed by phantom alerts.

### ADR-4: One-sided temporal window for live (instead of ±window_sec)
- **Context**: The original `temporal_query()` looks for evidence in the "future" too — live has no future at the moment a claim is made.
- **Decision**: For a newly arrived chunk, only check evidence already in `rolling_buffer` (past + current chunk). The confirm path re-runs **after** chunk N+1 (which contains the "future ±5-10s" of the claim in chunk N) has also arrived — this is exactly where the extra +5-10s latency comes from.
- **Trade-off**: Simple — reuses `temporal_query()` unchanged, just calls it one chunk-step later.

## 5. Risks & mitigations

| Risk | Mitigation |
|---|---|
| Seed API slow/erroring causes backlog buildup | Reduce retry budget (drop the 8s backoff on the live path, re-queue instead), monitor queue depth, autoscale workers |
| Extended Seed API outage | Circuit breaker: pause fast/confirm alerts, still persist chunks to `index_{stream_id}.jsonl` for backfill once the API recovers |
| False positives from the fast path | Clearly label alerts as "preliminary" on the dashboard, auto-reconcile once the confirm path runs |
| Backlog growth with many concurrent streams | Partition the Redis Stream by `stream_id`, scale the worker pool horizontally with the number of active streams |
| Continuous Seed call cost | `compliance_flags` is already generated per chunk — no extra call needed; to cut cost further, sample every other chunk (50s step) at the expense of higher latency |

## 6. Reuse from the existing codebase

- `pipeline/indexer.py::_call_seed_api`, `_parse_api_response`, `_normalize_emotion` → used as-is in the Seed Analysis Worker
- `analytics/compliance.py::temporal_query`, `run_compliance_check` → used as-is for the Confirm path, only the input source changes from `index_{video_id}.json` → Redis `rolling_buffer`
- `pipeline/retriever.py` caching pattern (`_CHROMA_CLIENT`/`_EMBEDDING_FN`) → applied similarly in the worker pool (each worker loads the model once)
