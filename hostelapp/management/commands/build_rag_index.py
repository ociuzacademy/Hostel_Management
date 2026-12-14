"""python manage.py build_rag_index

Builds the chatbot's knowledge base from rag_data/ files and the database
(same job as ingestion.py in the original rag_chatbot project)."""
from django.core.management.base import BaseCommand

from hostelapp.rag.ingestion import create_vectorstore


class Command(BaseCommand):
    help = 'Build the RAG chatbot vector database (FAISS) from rag_data/ and the database.'

    def handle(self, *args, **options):
        self.stdout.write('Starting document ingestion...')
        summary = create_vectorstore(verbose=True)
        self.stdout.write(self.style.SUCCESS(
            f"Vector database created: {summary['chunks']} chunks "
            f"({summary['files']} file pages, {summary['database']} hostel/menu/driver entries)."
        ))
