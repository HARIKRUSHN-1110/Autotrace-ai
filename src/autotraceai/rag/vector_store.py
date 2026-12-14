from pathlib import Path
import chromadb
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
from .documents import KnowledgeChunk


class EngineeringVectorStore:

    def __init__(
        self,
        database_path: str | Path = "data/chroma_db",
        collection_name: str = "engineering_knowledge",
    ):
        
        # creates a persistent local vector database
        self.client = chromadb.PersistentClient(path=str(database_path))

        # uses default 'all-MiniLM-L6-v2' embedding model to convert text into 384-dimensional vectors
        self.embedding_function = (DefaultEmbeddingFunction())

        self.collection = (
            self.client.get_or_create_collection(
                name=collection_name,
                embedding_function=self.embedding_function,
                configuration={
                    "hnsw": {
                        "space": "cosine"
                    }
                },
            )
        )

    def index_documents(self, chunks: list[KnowledgeChunk]) -> int:

        if not chunks:
            return 0
        # chromadb provides some methods for inserting and updating documents, so with upsert() - it provides both updating and inserting new records in database
        self.collection.upsert(
            ids=[chunk.chunk_id for chunk in chunks],

            documents=[chunk.content for chunk in chunks],

            metadatas=[{"source": chunk.source} for chunk in chunks]
        )

        return len(chunks)

    @property
    def document_count(self) -> int:

        return self.collection.count()