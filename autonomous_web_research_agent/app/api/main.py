from fastapi import FastAPI, HTTPException, UploadFile, File
from pydantic import BaseModel, Field
from pathlib import Path
import shutil
from app.services import research
from app.storage import list_history, get_history
from app.rag import ResearchKnowledgeBase, ingest_text_file

app = FastAPI(title="Autonomous Web Research API", version="1.0.0")

class ResearchRequest(BaseModel):
    query: str = Field(min_length=3, max_length=1000)
    use_cache: bool = True

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/research")
def create_research(request: ResearchRequest):
    try:
        return research(request.query, request.use_cache)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

@app.get("/history")
def history():
    return list_history()

@app.get("/history/{research_id}")
def history_item(research_id: str):
    item = get_history(research_id)
    if not item:
        raise HTTPException(status_code=404, detail="Research record not found")
    return item

@app.post("/documents/upload")
async def upload_document(file: UploadFile = File(...)):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".pdf", ".docx", ".txt", ".md"}:
        raise HTTPException(status_code=400, detail="Only PDF, DOCX, TXT, and MD are supported.")
    upload_dir = Path("data/uploads")
    upload_dir.mkdir(parents=True, exist_ok=True)
    destination = upload_dir / Path(file.filename).name
    with destination.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    try:
        parsed = ingest_text_file(destination)
        count = ResearchKnowledgeBase().add_documents(parsed["chunks"])
        return {"filename": file.filename, "chunks_indexed": count, "characters": parsed["characters"]}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1000)
    n_results: int = Field(default=5, ge=1, le=15)

@app.post("/knowledge/search")
def knowledge_search(request: AskRequest):
    try:
        return {"results": ResearchKnowledgeBase().search(request.question, request.n_results)}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
