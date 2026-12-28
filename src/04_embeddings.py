import json
import numpy as np
from sentence_transformers import SentenceTransformer
from tqdm import tqdm
from config import CHUNKS_JSON_PATH, EMBEDDING_MODEL, PROJECT_ROOT


def create_embeddings(chunks, model_name=EMBEDDING_MODEL, batch_size=32):
    model = SentenceTransformer(model_name)
    texts = [chunk["text"] for chunk in chunks]

    vectors = model.encode(
        texts,
        batch_size=batch_size,
        show_progress_bar=True,
        convert_to_numpy=True,
        normalize_embeddings=True
    )

    return model, np.asarray(vectors, dtype="float32")


def main():
    with open(CHUNKS_JSON_PATH, encoding="utf-8") as f:
        chunks = json.load(f)

    model, vectors = create_embeddings(chunks)

    np.save(PROJECT_ROOT / "artifacts" / "embeddings.npy", vectors) 

    with open(PROJECT_ROOT / "artifacts" / "embedding_info.json", "w", encoding="utf-8") as f:
        json.dump({
            "model_name": EMBEDDING_MODEL,
            "embedding_dimension": int(vectors.shape[1]),
            "number_of_vectors": int(vectors.shape[0]),
            "normalized": True
        }, f, indent=2)

    print("Embedding shape:", vectors.shape)
    print("Saved embeddings.npy")


if __name__ == "__main__":
    main()
