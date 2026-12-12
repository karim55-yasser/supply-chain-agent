from pathlib import Path

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams
from sentence_transformers import SentenceTransformer
from app.core.config import settings

from app.rag.chunking import load_chunks

STORAGE_DIR = Path(__file__).resolve().parents[2] / "qdrant_storage"
COLLECTION = "policies"

model = SentenceTransformer("all-MiniLM-L6-v2")
client = (
    QdrantClient(url=settings.qdrant_url)
    if settings.qdrant_url
    else QdrantClient(path=str(STORAGE_DIR))
)

def build_index():
    chunks = load_chunks()
    vectors = model.encode([c["text"] for c in chunks])

    # start from scratch so chunks are never duplicated
    if client.collection_exists(COLLECTION):
        client.delete_collection(COLLECTION)

    client.create_collection(
        collection_name=COLLECTION,
        vectors_config=VectorParams(size=384, distance=Distance.COSINE),
    )

    points = []
    for i, (chunk, vector) in enumerate(zip(chunks, vectors)):
        points.append(PointStruct(id=i, vector=vector.tolist(), payload=chunk))

    client.upsert(collection_name=COLLECTION, points=points)
    return len(points)