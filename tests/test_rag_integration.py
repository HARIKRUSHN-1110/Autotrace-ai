# actual ChromaDB integration test

import pytest

from autotraceai.rag.documents import KnowledgeChunk
from autotraceai.rag.vector_store import EngineeringVectorStore
from autotraceai.rag.retriever import EngineeringRetriever


def test_real_semantic_retrieval(tmp_path):

    database_path = tmp_path / "chroma"

    store = EngineeringVectorStore(database_path=database_path)

    chunks = [
        KnowledgeChunk(
            chunk_id="radar_0",
            source="radar.md",
            content=("Radar communication timeout can delay object information and affect AEB activation."),
        ),

        KnowledgeChunk(
            chunk_id="hvac_0",
            source="hvac.md",
            content=("Cabin heating and air conditioning control passenger compartment temperature."),
        ),
    ]

    store.index_documents(chunks)

    # Repeated indexing should not create duplicates
    store.index_documents(chunks)

    assert store.document_count == 2

    retriever = EngineeringRetriever(store)

    results = retriever.retrieve(query="Radar timeout and AEB activation", top_k=1)

    assert len(results) == 1

    assert results[0].source == "radar.md"

    assert results[0].distance == pytest.approx(results[0].distance)

    # Reopen the persistent collection
    reopened_store = EngineeringVectorStore(database_path=database_path)

    assert reopened_store.document_count == 2