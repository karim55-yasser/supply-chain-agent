from app.rag.store import COLLECTION, client, model


def search_policies(question: str, k: int = 3):
    # 1) turn the question into numbers
    query_vector = model.encode(question).tolist()

    # 2) ask Qdrant for the k closest chunks
    result = client.query_points(
        collection_name=COLLECTION,
        query=query_vector,
        limit=k,
    )

    # 3) return the chunks with their scores
    matches = []
    for point in result.points:
        matches.append(
            {
                "score": round(point.score, 3),
                "source": point.payload["source"],
                "section": point.payload["section"],
                "text": point.payload["text"],
            }
        )
    return matches