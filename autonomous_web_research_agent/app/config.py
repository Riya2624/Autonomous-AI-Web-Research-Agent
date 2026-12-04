from pathlib import Path
import os
from dotenv import load_dotenv

load_dotenv()

class Settings:
    GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
    SERPAPI_API_KEY = os.getenv("SERPAPI_API_KEY", "")
    GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
    MAX_SEARCH_QUERIES = int(os.getenv("MAX_SEARCH_QUERIES", "4"))
    MAX_SEARCH_RESULTS = int(os.getenv("MAX_SEARCH_RESULTS", "6"))
    MAX_RESEARCH_ITERATIONS = int(os.getenv("MAX_RESEARCH_ITERATIONS", "2"))
    MAX_PAGES_TO_EXTRACT = int(os.getenv("MAX_PAGES_TO_EXTRACT", "8"))
    REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "20"))
    USER_AGENT = os.getenv("USER_AGENT", "AutonomousResearchAgent/1.0")
    DATA_DIR = Path(os.getenv("DATA_DIR", "./data"))
    CHROMA_DIR = Path(os.getenv("CHROMA_DIR", "./data/chroma"))
    ENABLE_ARXIV = os.getenv("ENABLE_ARXIV", "true").lower() == "true"
    ENABLE_WEB_EXTRACTION = os.getenv("ENABLE_WEB_EXTRACTION", "true").lower() == "true"

settings = Settings()
settings.DATA_DIR.mkdir(parents=True, exist_ok=True)
