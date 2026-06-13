import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

ROOT_DIR = Path(__file__).parent

SEED_BACKEND: str = os.getenv("SEED_BACKEND", "mock")
ARK_API_KEY: str = os.getenv("ARK_API_KEY", "")
ARK_BASE_URL: str = os.getenv("ARK_BASE_URL", "https://ark.ap-southeast.bytepluses.com/api/v3")
ARK_MODEL_ID: str = os.getenv("ARK_MODEL_ID", "seed-2-0-mini-260428")

CHROMA_PATH: str = os.getenv("CHROMA_PATH", str(ROOT_DIR / "storage" / "chroma"))
KEYFRAMES_PATH: str = os.getenv("KEYFRAMES_PATH", str(ROOT_DIR / "storage" / "keyframes"))
CHUNKS_PATH: str = os.getenv("CHUNKS_PATH", str(ROOT_DIR / "storage" / "chunks"))

TOP_K: int = int(os.getenv("TOP_K", "5"))
BM25_WEIGHT: float = float(os.getenv("BM25_WEIGHT", "0.4"))
VECTOR_WEIGHT: float = float(os.getenv("VECTOR_WEIGHT", "0.6"))
RRF_K: int = int(os.getenv("RRF_K", "60"))

CHUNK_DURATION_SEC: int = 30
SCENE_THRESHOLD: float = 27.0
OVERLAP_SEC: int = 5
