# BX-T4 Video Intelligence Engine — Technical Overview

## Pipeline Flow

```mermaid
flowchart TD
    V[/"🎬 Video file (.mp4)"/]

    subgraph CHUNK["1. Chunker"]
        SD[PySceneDetect\nContentDetector threshold=27]
        FB[Fallback: Fixed 30s\nstep = 30-5 = 25s overlap]
        KF[ffmpeg extract\n3 keyframes per chunk\nstart / mid / end]
        CV[ffmpeg extract\nchunk video .mp4\n-c copy no re-encode]
        SD -->|fail| FB
    end

    subgraph INDEX["2. Indexer"]
        SEED["Seed 2.0 API\nBytePlus ModelArk\nbase64 video → JSON"]
        POST["Post-processing\nnormalize brand names\ndedup products"]
        CHROMA["ChromaDB\nmultilingual-e5-small\n384-dim cosine vectors"]
        BM25S["BM25Okapi\nunderthesea tokenizer\nbm25_video.pkl"]
        JSOND["JSON disk\nindex_video.json\nfull seed_output"]
        SEED --> POST --> CHROMA & BM25S & JSOND
    end

    subgraph RETRIEVE["3. Retriever"]
        BQ[BM25 search\nkeyword exact match]
        VQ[Vector search\nsemantic similarity]
        RRF["RRF merge\nscore = Σ w/(k+rank)\nk=60 w_bm25=0.4 w_vec=0.6"]
        BQ --> RRF
        VQ --> RRF
    end

    subgraph QA["4. Q&A"]
        CTX[Build context\ntranscript + scene\n+ products top-5]
        TEXTAPI["Seed 2.0 text API\nprompt + context\n→ JSON answer"]
        CTX --> TEXTAPI
    end

    subgraph COMPLY["5. Compliance"]
        TEMP["temporal_query()\ncondition_a → window ±Ns\n→ check condition_b"]
        RULES["Ruleset engine\nVN-001/002/003\nID-001/002"]
        REPORT[ComplianceReport\nviolations by severity]
        TEMP --> RULES --> REPORT
    end

    V --> CHUNK
    CHUNK --> KF & CV
    CV --> SEED
    BM25S --> BQ
    CHROMA --> VQ
    JSOND --> CTX
    JSOND --> TEMP
    RRF --> CTX
    RRF --> TEMP
```

---

## 1. Chunker

**PySceneDetect** compares the HSV color histogram between consecutive frames. A delta exceeding `threshold=27` marks a scene boundary. Falls back to fixed 30s chunks if detection fails.

| Parameter | Value |
|---|---|
| `CHUNK_DURATION_SEC` | 30s |
| `OVERLAP_SEC` | 5s |
| Step between chunks | 25s |
| 109s video | 4 chunks: 0s, 25s, 50s, 75s |

The 5s overlap ensures events near a chunk boundary aren't split across two chunks. ffmpeg extracts segments without re-encoding (`-c copy`) for speed.

---

## 2. Indexer — Distributed Storage Architecture

```mermaid
flowchart TD
    SEED_OUT["seed_output JSON\ntranscript / products / on_screen_text\nenergy_level / host_claims"]

    SEED_OUT -->|"transcript + transcript_en\n+ scene_description"| EMB["multilingual-e5-small\n384-dim vector"]
    EMB --> CHROMA[("ChromaDB\nchroma.sqlite3\ncosine similarity")]

    SEED_OUT -->|"transcript + scene\n+ product names + on_screen_text\n→ underthesea tokenize"| BM25C["BM25Okapi corpus"]
    BM25C --> BMPKL[("bm25_video.pkl\nInverted index")]

    SEED_OUT -->|full JSON| DISK[("index_video.json\nSource of truth\nfor compliance, Q&A,\nSKU timeline, energy curve")]
```

**Post-processing after each index run:**
- `_normalize_product_names()` — majority vote + fuzzy match (similarity > 0.6) merges drifted brand names into a canonical name
- `_dedup_products()` — removes duplicate products with the same `(name, action)` within a chunk

**Seed 2.0 output schema:**
```json
{
  "transcript": "original-language transcript",
  "transcript_en": "English translation",
  "language": "vi | th | id | en | mixed",
  "scene_description": "visual scene description",
  "products": [{"name": "", "action": "demo|mention|price_shown|compare", "price": null, "visible_in_frame": true, "confidence": 0.9}],
  "on_screen_text": [{"text": "", "category": "promotion|price|countdown|certificate|disclaimer"}],
  "audio_events": [{"event": "countdown|order_sound|applause|host_peak", "offset_sec": 5.0}],
  "energy_level": 7,
  "emotion": "excited | calm | urgent | playful",
  "host_claims": ["verifiable claim"],
  "compliance_flags": ["possible_unverified_claim"]
}
```

API retries: up to 3 attempts, backoff 2s / 4s / 8s. If all attempts fail → returns `_empty_seed_output()`.

---

## 3. Retriever — Hybrid BM25 + Vector + RRF

```mermaid
flowchart LR
    Q["Query"] -->|tokenize underthesea| BM["BM25\nkeyword rank"]
    Q -->|embed e5-small| VEC["ChromaDB\ncosine rank"]

    BM -->|"score += 0.4/(60+rank)"| RRF["RRF\nMerge"]
    VEC -->|"score += 0.6/(60+rank)"| RRF

    RRF -->|top 5| OUT["SearchResult\nchunk_id + score"]
```

| | BM25 | Vector |
|---|---|---|
| Strong when | Product names, prices, exact keywords | Semantics, paraphrasing |
| Example query | "Sappori 299k FREE SHIP" | "kitchen cleaning products" |
| Weakness | Doesn't understand synonyms | Misses exact keyword matches |

A chunk that ranks high in **both lists** has its RRF scores added together → ranks first.

---

## 4. Q&A

Retrieve top-5 chunks → build context (transcript + scene + products) → call the Seed 2.0 **text API** (the video itself is not re-sent) → parse the JSON response with a 3-level fallback (direct → strip markdown fence → regex extract).

| Question type | Example |
|---|---|
| Product | "How many products are there?" |
| Timeline | "Which product is demoed first?" |
| Price | "How much is the dish soap?" |
| Features | "What is the Sappori used for?" |
| Summary | "What is this video about?" |
| Host behavior | "Did the host demo it or just mention it?" |

---

## 5. Compliance

```mermaid
flowchart TD
    C["Chunks sorted by start_sec"]
    C --> A{"chunk has\ncondition_a?"}
    A -->|"claim: 'authentic'\nin host_claims"| W["Get chunks\nwithin window ±5s"]
    W --> B{"condition_b\nin window?"}
    B -->|"NO\ncertificate_shown"| V["⚠ TemporalViolation\nrule_id + severity"]
    B -->|"HAS evidence"| OK["✓ Pass"]
    A -->|no match| SKIP["Skip"]
```

**5 existing rules:**

| Rule | Severity | Trigger | Required/Exception |
|---|---|---|---|
| VN-001 | HIGH | "chính hãng" / "cam kết chính hãng" (authentic / guaranteed authentic) | certificate_shown or disclaimer ±5s |
| VN-002 | MEDIUM | "số 1" / "tốt nhất" / "duy nhất" (number one / best / only) | citation_shown ±5s |
| VN-003 | LOW | "giảm giá" / "sale" / "khuyến mãi" (discount / sale / promotion) | price or promotion ±10s |
| ID-001 | HIGH | "asli" / "original" | certificate_shown ±5s |
| ID-002 | MEDIUM | "nomor satu" / "terbaik" (number one / best) | citation_shown ±5s |

---

## Storage layout

```
storage/
├── chroma/
│   ├── chroma.sqlite3          ← ChromaDB vectors
│   ├── bm25_{video_id}.pkl     ← BM25 inverted index
│   └── index_{video_id}.json   ← Full seed_output (source of truth)
├── keyframes/
│   └── {video_id}/
│       ├── chunk_0000_start.jpg
│       ├── chunk_0000_mid.jpg
│       └── chunk_0000_end.jpg
└── chunks/
    └── {video_id}/
        └── chunk_0000.mp4
```

---

## Tech stack

| Layer | Library | Purpose |
|---|---|---|
| Video chunking | `scenedetect` + `ffmpeg` | Scene detection, extract frames/segments |
| Multimodal AI | `openai` SDK → BytePlus ModelArk | Seed 2.0 video & text inference |
| Vector store | `chromadb` | Persistent embeddings + cosine search |
| Embedding | `sentence-transformers` `intfloat/multilingual-e5-small` | Local multilingual embeddings |
| Keyword search | `rank_bm25` BM25Okapi | TF-IDF sparse retrieval |
| Vietnamese NLP | `underthesea` | Word tokenization |
| Merge | RRF (Reciprocal Rank Fusion) | Hybrid search combination |
| CLI | `click` + `rich` | Terminal interface & display |

---

## Issues Encountered & Fixes

| Issue | Cause | Fix |
|---|---|---|
| Inconsistent brand names ("Sapporo" vs "Sappori") | Seed 2.0 mis-extracts in early chunks before the logo is clearly visible | `_normalize_product_names()` — majority vote + fuzzy similarity > 0.6 |
| Duplicate products within the same chunk | Seed lists the same product twice | `_dedup_products()` — dedup by `(name, action)` |
| `cited_timestamps` crashes when formatting | Seed returns `"0s-30s"`, a nested list `[[0,30]]`, or a plain string | `_to_floats()` regex-extracts numbers and flattens lists |
| `query`/`compliance` can't find the index | `_INDEX_CACHE` is in-memory and lost on a new process | Persist `index_{video_id}.json` to disk; `load_index()` reloads it |
| Embedding model reloaded on every query | `_vector_search()` re-initialized it on every call | Module-level cache `_CHROMA_CLIENT` + `_EMBEDDING_FN` |

---

## Not Yet Implemented (from original spec)

| Feature | Priority | Notes |
|---|---|---|
| `main.py analytics sku` — SKU timeline CLI | P1 | `analytics/sku_timeline.py` module exists, not yet exposed |
| `main.py analytics energy` — Energy curve CLI | P1 | `analytics/energy_curve.py` module exists, not yet exposed |
| On-screen text search (`text:FREE SHIP` → timestamps) | P1 | Needs a dedicated command; data already available in `on_screen_text[]` |
| Keyframe display in Q&A output | P1 | `keyframe_paths` exists on `QAResult` but isn't rendered to the terminal |
| Audio event dedup in overlap regions | P2 | Chunks N and N+1 share 5s — events in the overlap may be double-counted |

## Suggested Next Improvements

| Improvement | Rationale |
|---|---|
| Server/daemon mode | Each cold start (`uv run`) reloads the embedding model (~15s) — a persistent process would avoid this |
| Better prompt engineering | Seed sometimes returns `cited_timestamps` as a string range — needs clearer format instructions |
| Multi-video index | Each video currently has its own index; no cross-video querying yet |
| Confidence threshold | Chunks with `confidence < 0.7` should be flagged for human review instead of trusted outright |
| Longer video strategy | Videos >30 min need a different chunking strategy (scene clustering instead of a sliding window) |
