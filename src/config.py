from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
#DATA_DIR = PROJECT_DIR / "data"
#ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"

# PDF input path
PDF_PATH = PROJECT_ROOT / "data" / "sebi_regulations.pdf"

# Extracted JSON output path
RAW_JSON_PATH = (
    PROJECT_ROOT / "data" / "processed" / "raw_extraction.json"
)

# Consider bottom 20% of page for footnote detection
FOOTNOTE_BOTTOM_FRACTION = 0.80


# Copy your uploaded PDF into data/ and update this filename if needed.
#PDF_PATH = DATA_DIR / "sebi_lodr_regulations_2015.pdf"

#RAW_JSON_PATH = ARTIFACTS_DIR / "raw_pages.json"
STRUCTURED_JSON_PATH = PROJECT_ROOT / "data" / "processed" / "structured_document.json"
CHUNKS_JSON_PATH = PROJECT_ROOT / "artifacts" / "chunks.json"
#FAISS_INDEX_PATH = ARTIFACTS_DIR / "sebi.index"
#INDEX_INFO_PATH = ARTIFACTS_DIR / "index_info.json"

# Good small starting model. For stronger retrieval, test BAAI/bge-base-en-v1.5.
#EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"

# Chunking is character-based to avoid an extra tokenizer dependency.
CHUNK_SIZE = 2200
CHUNK_OVERLAP = 250

# Lines in the bottom region that look like numbered amendment footnotes
# are retained separately rather than mixed into the main provision text.
#FOOTNOTE_BOTTOM_FRACTION = 0.82

#ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
#DATA_DIR.mkdir(parents=True, exist_ok=True)
