# BX-T4 — Video Intelligence Engine

Analytics engine for Southeast Asian e-commerce livestreams: video chunking,
multimodal extraction via Seed 2.0, hybrid search, timestamp-cited Q&A, and
compliance checking that cross-references host claims against visual evidence.

## Pipeline

```
Video (.mp4)
  → 1. Chunker      — PySceneDetect (fallback: fixed 30s chunks / 5s overlap) + ffmpeg keyframes/segments
  → 2. Indexer      — Seed 2.0 (BytePlus ModelArk) → ChromaDB (vector) + BM25 + JSON on disk
  → 3. Retriever    — Hybrid BM25 + vector search, merged via RRF
  → 4. Q&A          — Retrieve top-k chunks → Seed 2.0 text API → answer + cited timestamps
  → 5. Compliance   — temporal_query() checks host_claims against evidence using VN/ID rulesets
```

For architecture details, data schemas, and storage layout, see
[`docs/technical-overview.md`](docs/technical-overview.md).

For the proposed real-time alerting extension for live streams, see
[`docs/live-compliance-architecture.md`](docs/live-compliance-architecture.md).

## Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

`ffmpeg` and `ffprobe` must be available on `PATH` (used for chunking/keyframe extraction).

Create a `.env` file from `.env.example`:

```bash
cp .env.example .env
```

| Variable | Description |
|---|---|
| `SEED_BACKEND` | `mock` (default, no API calls) or a real model ID (e.g. `seed-2-0-mini-260428`) |
| `ARK_API_KEY` / `ARK_BASE_URL` / `ARK_MODEL_ID` | BytePlus ModelArk credentials — only needed when `SEED_BACKEND != mock` |
| `CHROMA_PATH` / `KEYFRAMES_PATH` / `CHUNKS_PATH` | Output paths for generated data (default under `storage/`) |
| `TOP_K` / `BM25_WEIGHT` / `VECTOR_WEIGHT` / `RRF_K` | Hybrid retrieval parameters |

## Usage

```bash
# Index a video: chunking → Seed 2.0 → ChromaDB + BM25
python main.py index path/to/video.mp4 --video-id my_video

# Ask questions about the video content, with cited timestamps
python main.py query path/to/video.mp4 "Which product is demoed first?" --video-id my_video

# Run compliance check: host claims vs. visual evidence
python main.py compliance path/to/video.mp4 --video-id my_video --country VN
```

With `SEED_BACKEND=mock`, all commands run entirely against mock fixtures
(`tests/fixtures/mock_responses.py`) without consuming API credits.

## Tests

```bash
pytest
```

## Tech stack

| Layer | Library |
|---|---|
| Video chunking | `scenedetect`, `ffmpeg` |
| Multimodal AI | `openai` SDK → BytePlus ModelArk Seed 2.0 |
| Vector store | `chromadb` + `sentence-transformers` (`intfloat/multilingual-e5-small`) |
| Keyword search | `rank_bm25` + `underthesea` (Vietnamese tokenizer) |
| CLI | `click` + `rich` |
