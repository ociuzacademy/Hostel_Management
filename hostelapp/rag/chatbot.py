"""Ask a question: retrieve -> add live data -> generate answer -> sources.

Same steps as rag_chatbot/app/chatbot.py, adapted for the hostel website."""

import logging
import re

from . import live_data
from .llm import LLMUnavailable, generate_answer
from .retrieval import get_retriever, retrieve_documents

log = logging.getLogger(__name__)


# -----------------------------
# Create context
# -----------------------------

def create_context(documents):
    return '\n\n'.join(document.page_content for document in documents)


# -----------------------------
# Create source information
# -----------------------------

def get_sources(documents):
    sources = []
    for document in documents:
        metadata = document.metadata
        source = metadata.get('source', 'Unknown')
        page = metadata.get('page', None)
        source_info = f'{source} - Page {page + 1}' if page is not None else source
        if source_info not in sources:
            sources.append(source_info)
    return sources


def format_history(history):
    lines = []
    for turn in history or []:
        who = 'User' if turn.get('role') == 'user' else 'Assistant'
        lines.append(f"{who}: {turn.get('text', '')[:500]}")
    return '\n'.join(lines)


FOLLOW_UP_WORDS = {'it', 'its', 'that', 'this', 'they', 'them', 'there', 'those', 'these', 'one', 'same', 'more'}
PERSONAL_WORDS = {'my', 'mine', 'me', 'i', 'booking', 'bookings', 'room', 'ride', 'rides', 'cab', 'notification', 'notifications', 'status', 'fare', 'payment'}


def _words(text):
    return set(re.findall(r"[a-z']+", text.lower()))


def _clean(text):
    text = re.sub(r'[#*`>]+', ' ', text)
    return ' '.join(text.split())


def _fallback_answer(question, documents, live, account):
    """Used when Gemini is not available: show what was found instead."""
    parts = ["The AI assistant is not available right now, but here is what I found:"]
    if account and _words(question) & PERSONAL_WORDS:
        parts.append('Your account:')
        parts.extend('  ' + line for line in account.splitlines()[1:])
    parts.extend('• ' + note for note in live[:3])
    for doc in documents[:3]:
        snippet = _clean(doc.page_content)
        parts.append('• ' + (snippet[:220] + '…' if len(snippet) > 220 else snippet))
    if len(parts) == 1:
        return "Sorry, the AI assistant is not available right now and I couldn't find anything about that."
    return '\n'.join(parts)


# -----------------------------
# Ask question
# -----------------------------

def ask_question(question, user_id=None, history=None, retriever=None):
    """Answer one question. Returns (answer, sources).

    user_id is only passed for logged-in users (residents / students), so the
    bot can answer "is my room booking accepted?" with their own data."""

    # A follow-up like "how much is it?" needs the earlier question to find
    # the right documents, so the last user message is added to the search
    # when the new question refers back to it (it, that, they...).
    search_text = question
    last_user = next((t['text'] for t in reversed(history or []) if t.get('role') == 'user'), '')
    if last_user and len(question.split()) <= 8 and (_words(question) & FOLLOW_UP_WORDS):
        search_text = f'{last_user} {question}'

    # Retrieve relevant documents
    documents = retrieve_documents(search_text, retriever or get_retriever())

    # Create context
    context = create_context(documents)
    live = live_data.live_details(documents)
    account = live_data.user_context(user_id) if user_id else ''

    # Generate answer
    try:
        answer = generate_answer(
            question,
            context,
            live='\n'.join(live),
            account=account,
            history=format_history(history),
        )
    except LLMUnavailable:
        answer = _fallback_answer(question, documents, live, account)

    # Get sources
    sources = get_sources(documents)
    if account:
        sources.append('Your account')
    return answer, sources
