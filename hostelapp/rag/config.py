"""Settings for the RAG chatbot. Values come from settings.py / .env."""

from pathlib import Path

from django.conf import settings


def data_dir():
    """Folder with PDF / DOCX / TXT / MD files the chatbot should know."""
    return Path(getattr(settings, 'RAG_DATA_DIR', Path(settings.BASE_DIR) / 'rag_data'))


def vectorstore_dir():
    """Folder where the FAISS vector database is saved."""
    return Path(getattr(settings, 'RAG_VECTORSTORE_DIR', Path(settings.BASE_DIR) / 'rag_vectorstore'))


EMBEDDING_MODEL = getattr(settings, 'RAG_EMBEDDING_MODEL', 'sentence-transformers/all-MiniLM-L6-v2')
LLM_MODEL = getattr(settings, 'RAG_LLM_MODEL', 'gemini-2.5-flash')
TOP_K = int(getattr(settings, 'RAG_TOP_K', 4))
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200

# How many past messages are kept for follow-up questions.
HISTORY_MESSAGES = 6
# Simple protection for the API key: questions allowed per session per minute.
MAX_QUESTIONS_PER_MINUTE = int(getattr(settings, 'RAG_MAX_QUESTIONS_PER_MINUTE', 10))


def google_api_key():
    return getattr(settings, 'GOOGLE_API_KEY', '') or ''


_embeddings = None


def get_embeddings():
    """Same embedding model as the original rag_chatbot project.

    Loaded once and reused, because loading the model takes a few seconds."""
    global _embeddings
    if _embeddings is None:
        from langchain_huggingface import HuggingFaceEmbeddings
        _embeddings = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL)
    return _embeddings
