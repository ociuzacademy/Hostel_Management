"""Load the FAISS vector database and find the chunks closest to a question."""

import logging
import time

from . import config, ingestion

log = logging.getLogger(__name__)

_vectorstore = None
_last_stale_check = 0.0
STALE_CHECK_SECONDS = 30


def reset_cache():
    global _vectorstore
    _vectorstore = None


def load_vectorstore():
    from langchain_community.vectorstores import FAISS

    folder = config.vectorstore_dir()
    if not (folder / 'index.faiss').exists():
        raise FileNotFoundError('Vector database not found. Run: python manage.py build_rag_index')
    # The index is a file this project created itself, so loading it is safe.
    return FAISS.load_local(str(folder), config.get_embeddings(), allow_dangerous_deserialization=True)


def get_vectorstore():
    """Return the vector database, rebuilding it if hostels, menus or drivers changed."""
    global _vectorstore, _last_stale_check

    now = time.monotonic()
    if _vectorstore is None or now - _last_stale_check > STALE_CHECK_SECONDS:
        _last_stale_check = now
        if ingestion.index_is_stale():
            log.info('Chatbot knowledge is out of date, rebuilding...')
            ingestion.create_vectorstore()
            _vectorstore = None
    if _vectorstore is None:
        _vectorstore = load_vectorstore()
    return _vectorstore


def get_retriever():
    return get_vectorstore().as_retriever(search_type='similarity', search_kwargs={'k': config.TOP_K})


def retrieve_documents(query, retriever=None):
    if retriever is None:
        retriever = get_retriever()
    return retriever.invoke(query)
