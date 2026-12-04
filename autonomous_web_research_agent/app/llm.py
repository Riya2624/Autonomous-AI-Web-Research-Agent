from langchain_groq import ChatGroq
from app.config import settings

def get_llm(temperature: float = 0):
    if not settings.GROQ_API_KEY:
        raise RuntimeError(
            "GROQ_API_KEY is missing. Copy .env.example to .env and add your Groq API key."
        )
    return ChatGroq(
        model=settings.GROQ_MODEL,
        temperature=temperature,
        api_key=settings.GROQ_API_KEY,
        max_retries=2,
    )
