import pytest

from autotraceai.rag.documents import KnowledgeChunk, chunk_text,load_knowledge_documents
from autotraceai.rag.retriever import EngineeringRetriever
from unittest.mock import Mock


def test_empty_document():

    assert chunk_text("") == []


def test_short_document():

    result = chunk_text("Radar communication timeout", chunk_size=10, overlap=2)

    assert result == ["Radar communication timeout"]

def test_document_chunking():

    text = "one two three four five six"

    result = chunk_text( text, chunk_size=4, overlap=2)
    assert result == ["one two three four", "three four five six"]

def test_chunk_overlap():

    result = chunk_text("one two three four five", chunk_size=3, overlap=1)

    assert result[0].split()[-1] == "three"

    assert result[1].split()[0] == "three"


@pytest.mark.parametrize("size, overlap", [(0, 0), (5, -1), (5, 5), (5, 6)])
def test_invalid_chunk_configuration(size, overlap):

    with pytest.raises(ValueError):

        chunk_text("Sample document", chunk_size=size, overlap=overlap)

def test_load_knowledge_document(tmp_path):

    path = tmp_path / "radar.md"

    path.write_text("Radar communication timeout.", encoding="utf-8")

    documents = load_knowledge_documents(tmp_path)

    assert len(documents) == 1

    assert documents[0].source == "radar.md"

    assert documents[0].chunk_id == "radar_0"

    assert documents[0].content == ("Radar communication timeout.")


def test_missing_knowledge_directory(tmp_path):

    with pytest.raises(FileNotFoundError):

        load_knowledge_documents(tmp_path / "missing")

# Retrieval tests
# A mock object simulates the behavior of another component. Instead of actually calling ChromaDB and generating embeddings during every unit test, we can provide a predefined database response. Mocking allows to test retrieval logic independently of the external database implementation. However, mock tests cannot verify whether semantic search retrieves relevant engineering knowledge. so still need an integration test.
@pytest.fixture
def mock_vector_store():

    store = Mock()

    store.document_count = 1

    store.collection.query.return_value = {
        "ids": [
            ["radar_0"]
        ],

        "documents": [
            ["Radar communication timeout."]
        ],

        "metadatas": [
            [{"source": "radar.md"}]
        ],

        "distances": [
            [0.15]
        ],
    }

    return store


def test_retrieval_result(mock_vector_store):

    retriever = EngineeringRetriever(mock_vector_store)

    results = retriever.retrieve("Radar timeout")

    assert len(results) == 1

    assert results[0].source == "radar.md"

    assert results[0].chunk_id == "radar_0"

    assert results[0].distance == pytest.approx(0.15)


def test_empty_query(mock_vector_store):

    retriever = EngineeringRetriever(mock_vector_store)

    with pytest.raises(ValueError):

        retriever.retrieve("")


def test_empty_database(mock_vector_store):

    mock_vector_store.document_count = 0

    retriever = EngineeringRetriever(mock_vector_store)

    assert retriever.retrieve("Radar timeout") == []

    mock_vector_store.collection.query.assert_not_called()


def test_top_k_limited_by_database(mock_vector_store):

    retriever = EngineeringRetriever(mock_vector_store)

    retriever.retrieve(query="Radar timeout", top_k=10)

    arguments = (mock_vector_store.collection.query.call_args.kwargs)

    assert arguments["n_results"] == 1


@pytest.mark.parametrize( "top_k", [0, -1, True, 1.5], )
def test_invalid_top_k( mock_vector_store, top_k, ):

    retriever = EngineeringRetriever(mock_vector_store)

    with pytest.raises(ValueError):

        retriever.retrieve("Radar timeout", top_k=top_k)