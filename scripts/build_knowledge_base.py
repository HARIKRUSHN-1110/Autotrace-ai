import argparse

from pathlib import Path
from autotraceai.rag.documents import load_knowledge_documents
from autotraceai.rag.vector_store import EngineeringVectorStore


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--rebuild", action="store_true")

    args = parser.parse_args()

    project_root = (Path(__file__).resolve().parents[1])

    knowledge_path = (project_root / "data/knowledge")

    database_path = (project_root / "data/chroma_db")

    chunks = load_knowledge_documents(directory=knowledge_path, chunk_size=80, overlap=15)

    if not chunks:
        raise ValueError("No knowledge documents found.")

    vector_store = EngineeringVectorStore(database_path=database_path)

    if args.rebuild:

        vector_store.client.delete_collection(name="engineering_knowledge")

        vector_store = EngineeringVectorStore(database_path=database_path)

    indexed_count = vector_store.index_documents(chunks)

    print("\n--- Engineering Knowledge Base ---")

    print("Source documents: " f"{len({chunk.source for chunk in chunks})}")

    print(f"Indexed chunks: {indexed_count}")

    print("Stored chunks: " f"{vector_store.document_count}")

    print(f"Database location: {database_path}")


if __name__ == "__main__":
    main()