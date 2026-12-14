from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class KnowledgeChunk:

    chunk_id: str
    source: str
    content: str


def chunk_text(
    text: str,
    chunk_size: int = 80,
    overlap: int = 15,
) -> list[str]:

    if chunk_size <= 0:
        raise ValueError("Chunk size must be positive.")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("Overlap must be smaller than chunk size.")

    words = text.split()

    chunks = []

    step = chunk_size - overlap

    for start in range(0, len(words), step):

        end = start + chunk_size

        chunk = " ".join(words[start:end])
        chunks.append(chunk)

        if end >= len(words):
            break

    return chunks


def load_knowledge_documents(
    directory: str | Path,
    chunk_size: int = 80,
    overlap: int = 15,
) -> list[KnowledgeChunk]:

    directory = Path(directory)

    if not directory.is_dir():
        raise FileNotFoundError(f"Knowledge directory not found: {directory}")

    documents = []

    for path in sorted(directory.glob("*.md")):

        text = path.read_text(encoding="utf-8").strip()

        chunks = chunk_text(text=text, chunk_size=chunk_size, overlap=overlap)

        for index, content in enumerate(chunks):

            documents.append(
                KnowledgeChunk(
                    chunk_id=f"{path.stem}_{index}",
                    source=path.name,
                    content=content,
                )
            )

    return documents