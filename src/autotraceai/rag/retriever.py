from dataclasses import dataclass

from .vector_store import EngineeringVectorStore


@dataclass(frozen=True)
class RetrievedKnowledge:

    chunk_id: str
    source: str
    content: str
    distance: float


class EngineeringRetriever:

    def __init__(
        self,
        vector_store: EngineeringVectorStore
    ):

        self.vector_store = vector_store

    def retrieve(
        self,
        query: str,
        top_k: int = 3,
    ) -> list[RetrievedKnowledge]:

        if not isinstance(query, str) or not query.strip():
            raise ValueError("Query cannot be empty.")

        if (
            not isinstance(top_k, int)
            or isinstance(top_k, bool)
            or top_k <= 0
        ):
            raise ValueError("top_k must be a positive integer.")
        count = self.vector_store.document_count

        if count == 0:
            return []

        results = (
            self.vector_store.collection.query(
                query_texts=[query],
                n_results=min(top_k, count),
                include=["documents", "metadatas", "distances"],
            )
        )

        retrieved_documents = []

        for chunk_id, content, metadata, distance in zip(
            results["ids"][0],
            results["documents"][0],
            results["metadatas"][0],
            results["distances"][0],
        ):

            retrieved_documents.append(
                RetrievedKnowledge(
                    chunk_id=chunk_id,
                    source=metadata["source"],
                    content=content,
                    distance=float(distance),
                )
            )

        return retrieved_documents