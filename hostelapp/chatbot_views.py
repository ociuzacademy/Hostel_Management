"""Web endpoints for the RAG chatbot widget."""
import json
import logging
import time

from django.http import JsonResponse
from django.views.decorators.http import require_POST

from .rag import config
from .rag.chatbot import ask_question

log = logging.getLogger(__name__)

MAX_QUESTION_LENGTH = 500


def _too_many_questions(request):
    now = time.time()
    recent = [t for t in request.session.get('chat_times', []) if now - t < 60]
    if len(recent) >= config.MAX_QUESTIONS_PER_MINUTE:
        request.session['chat_times'] = recent
        return True
    recent.append(now)
    request.session['chat_times'] = recent
    return False


@require_POST
def chatbot_ask(request):
    try:
        payload = json.loads(request.body or '{}')
    except ValueError:
        payload = {}
    question = str(payload.get('question', '')).strip()

    if not question:
        return JsonResponse({'error': 'Please type a question.'}, status=400)
    if len(question) > MAX_QUESTION_LENGTH:
        return JsonResponse({'error': f'Please keep questions under {MAX_QUESTION_LENGTH} characters.'}, status=400)
    if _too_many_questions(request):
        return JsonResponse({'error': 'You are asking very quickly. Please wait a minute and try again.'}, status=429)

    # Personal answers (room bookings, rides, notifications) only for logged-in users.
    user_id = request.session.get('id') if request.session.get('role') == 'user' else None
    history = request.session.get('chat_history', [])

    try:
        answer, sources = ask_question(question, user_id=user_id, history=history)
    except Exception:
        log.exception('Chatbot failed')
        return JsonResponse({'error': 'Sorry, the assistant had a problem. Please try again later.'}, status=500)

    history = (history + [{'role': 'user', 'text': question}, {'role': 'bot', 'text': answer}])[-config.HISTORY_MESSAGES:]
    request.session['chat_history'] = history
    return JsonResponse({'answer': answer, 'sources': sources})


@require_POST
def chatbot_clear(request):
    request.session.pop('chat_history', None)
    return JsonResponse({'ok': True})
