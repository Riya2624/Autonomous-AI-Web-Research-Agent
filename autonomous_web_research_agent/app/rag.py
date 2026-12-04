from pathlib import Path
from typing import Iterable
import chromadb
from chromadb.utils import embedding_functions
from app.config import settings

class ResearchKnowledgeBase:
    """Local ChromaDB knowledge base. Embeddings are generated locally."""
    def __init__(self):
        settings.CHROMA_DIR.mkdir(parents=True, exist_ok=True)
        self.client = chromadb.PersistentClient(path=str(settings.CHROMA_DIR))
        embedder = embedding_functions.SentenceTransformerEmbeddingFunction(
            model_name="sentence-transformers/all-MiniLM-L6-v2"
        )
        self.collection = self.client.get_or_create_collection(
            name="research_documents",
            embedding_function=embedder,
            metadata={"hnsw:space": "cosine"},
        )

    def add_documents(self, documents: list[dict], batch_size: int = 50) -> int:
        added = 0
        for start in range(0, len(documents), batch_size):
            batch = documents[start:start + batch_size]
            ids, texts, metadatas = [], [], []
            for doc in batch:
                text = (doc.get("text") or doc.get("content") or "").strip()
                if not text:
                    continue
                doc_id = doc.get("id") or f"doc-{start}-{len(ids)}"
                ids.append(str(doc_id))
                texts.append(text[:12000])
                metadatas.append({
                    "source": str(doc.get("source", "upload")),
                    "filename": str(doc.get("filename", "")),
                    "url": str(doc.get("url", "")),
                })
            if ids:
                self.collection.upsert(ids=ids, documents=texts, metadatas=metadatas)
                added += len(ids)
        return added

    def search(self, query: str, n_results: int = 5) -> list[dict]:
        if self.collection.count() == 0:
            return []
        result = self.collection.query(query_texts=[query], n_results=min(n_results, self.collection.count()))
        output = []
        for i, text in enumerate(result.get("documents", [[]])[0]):
            output.append({
                "text": text,
                "metadata": result.get("metadatas", [[]])[0][i],
                "distance": result.get("distances", [[]])[0][i],
            })
        return output

def ingest_text_file(path: str | Path) -> dict:
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        import fitz
        doc = fitz.open(path)
        text = "\n".join(page.get_text() for page in doc)
    elif suffix == ".docx":
        from docx import Document
        doc = Document(path)
        text = "\n".join(p.text for p in doc.paragraphs)
    elif suffix in {".txt", ".md"}:
        text = path.read_text(encoding="utf-8", errors="ignore")
    else:
        raise ValueError("Supported upload types: PDF, DOCX, TXT, MD")
    chunks = []
    chunk_size, overlap = 1200, 180
    for start in range(0, len(text), chunk_size - overlap):
        chunk = text[start:start + chunk_size].strip()
        if chunk:
            chunks.append({
                "id": f"{path.stem}-{start}",
                "text": chunk,
                "filename": path.name,
                "source": "uploaded_document",
            })
    return {"filename": path.name, "chunks": chunks, "characters": len(text)}
