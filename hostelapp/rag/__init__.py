"""RAG chatbot for the Hostel Management website.

Built the same way as the separate rag_chatbot project:
  ingestion.py  -> load documents + database, split, embed, save FAISS index
  retrieval.py  -> load the index and find relevant chunks
  llm.py        -> Gemini model and prompt
  chatbot.py    -> ask_question(): retrieve, add live data, answer, sources
plus live_data.py for rooms left, driver availability, ratings and the
logged-in user's own bookings, rides and notifications.
"""
