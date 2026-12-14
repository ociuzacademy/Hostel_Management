# HostelBot – RAG chatbot for Hostel Management

HostelBot answers questions about hostels, room types, facilities, prices,
rooms left, the mess menu, cab drivers and fares, and how to use the website.
Logged-in users can also ask about their own room bookings, cab rides and
notifications.

It is built the same way as the separate `rag_chatbot` project
(LangChain + HuggingFace `all-MiniLM-L6-v2` embeddings + FAISS + Gemini 2.5 Flash),
moved inside Django.

## Setup
```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env             # then add your GOOGLE_API_KEY
python manage.py migrate
python manage.py build_rag_index   # first run downloads the embedding model (~90 MB)
python manage.py runserver
```
The chat button (💬) appears at the bottom-right of the home page and every user page.

## Where the chatbot's knowledge comes from
| Source | What | How it updates |
|---|---|---|
| `rag_data/` folder | `help_guide.md` (how to use the site) plus any PDF, DOCX, TXT or MD you add (e.g. hostel rules, fees) | Automatically when files change |
| Database | Active hostels (location, room types, facilities, price, contact, description), mess menus, active cab drivers (vehicle, seats, rate per km) | Automatically when they change (checked every 30 seconds) |
| Live, at question time | Rooms left, driver availability, average ratings, latest reviews | Always current, no rebuild |
| Live, logged-in user only | That user's current hostel, room bookings, cab rides (fare, payment) and unread notifications | Always current, never stored in the shared index |

Inactive hostels and drivers are never shown.

## Files
```
hostelapp/rag/
    config.py      settings, embedding model
    ingestion.py   load files + database, split, embed, save FAISS index
    retrieval.py   load index (auto-rebuild when data changes), find top 4 chunks
    live_data.py   rooms left, availability, ratings, the user's own bookings/rides/notifications
    llm.py         Gemini model and prompt
    chatbot.py     ask_question(): retrieve -> live data -> answer -> sources
hostelapp/chatbot_views.py                 /chatbot/ask/ and /chatbot/clear/
hostelapp/templates/chatbot/widget.html    the chat window
hostelapp/management/commands/build_rag_index.py
rag_data/help_guide.md
```

## Behaviour
- Answers only from the website's information; says so when it doesn't know.
- Remembers the last few messages, so follow-ups like "how much is it?" work.
- Without a `GOOGLE_API_KEY`, or if Gemini fails, it still replies with the most relevant information it found.
- Each browser session can ask up to 10 questions per minute (protects your API key).

## Other changes
- Opening the login page now clears the session. The "Logout" button links to the login page, so before this the old user stayed logged in (and the chatbot would have shown their bookings to the next person).
- `hostelapp/utils.py` no longer sends a Google Maps request every time the server starts (the example code now only runs when the file is run directly), and its request has a timeout.
- Added `requirements.txt` (the project didn't have one).

## Tests
`python manage.py test hostelapp` (13 tests; they use a stand-in embedding and a fake Gemini reply, so no internet is needed).
