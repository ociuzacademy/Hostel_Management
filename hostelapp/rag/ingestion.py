"""Build the chatbot's knowledge base (the FAISS vector database).

Two kinds of knowledge go in:
  1. Files in the rag_data/ folder (PDF, DOCX, TXT, MD), e.g. the help guide.
  2. From the database: active hostels, their mess menus, and active cab drivers.

Things that change all the time (rooms left, driver availability, ratings,
reviews) are NOT stored here. They are added live from the database when a
question is asked, so answers stay up to date without rebuilding.

Run it with:  python manage.py build_rag_index
The chatbot also rebuilds automatically when hostels, menus or drivers change."""

import hashlib
import json
import logging
import threading

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from . import config

log = logging.getLogger(__name__)

FINGERPRINT_FILE = 'fingerprint.json'
_build_lock = threading.Lock()


# -----------------------------
# Load files from rag_data/
# -----------------------------

def _load_docx(path):
    import docx  # python-docx
    document = docx.Document(str(path))
    text = '\n'.join(p.text for p in document.paragraphs if p.text.strip())
    return [Document(page_content=text, metadata={'source': path.name})]


def load_file_documents():
    documents = []
    folder = config.data_dir()
    if not folder.exists():
        return documents

    for path in sorted(folder.iterdir()):
        suffix = path.suffix.lower()
        try:
            if suffix == '.pdf':
                from langchain_community.document_loaders import PyPDFLoader
                for doc in PyPDFLoader(str(path)).load():
                    doc.metadata['source'] = path.name
                    documents.append(doc)
            elif suffix == '.docx':
                documents.extend(_load_docx(path))
            elif suffix in ('.txt', '.md'):
                text = path.read_text(encoding='utf-8', errors='ignore')
                documents.append(Document(page_content=text, metadata={'source': path.name}))
        except Exception as exc:
            log.warning('Could not read %s: %s', path.name, exc)
    return documents


# -----------------------------
# Load hostels, menus and drivers from the database
# -----------------------------

def _public_hostels():
    """Hostels that users can see in the hostel list (active ones)."""
    from ..models import Hostel
    return Hostel.objects.filter(is_active=True).order_by('id')


def _public_drivers():
    from ..models import DriverRegister
    return DriverRegister.objects.filter(is_active=True).order_by('id')


def load_database_documents():
    from ..models import Menu

    documents = []
    hostels = list(_public_hostels())

    for h in hostels:
        meals = Menu.objects.filter(hostel=h).order_by('meal_type', 'meal_name')
        meal_list = ', '.join(f'{m.meal_name} ({m.meal_type}) - Rs. {m.price}' for m in meals)
        text = (
            f'Hostel: {h.name}\n'
            f'Location: {h.location}\n'
            f'Room types: {h.room_types}\n'
            f'Facilities: {h.facilities}\n'
            f'Price per night: Rs. {h.price_per_night}\n'
            f'Owner: {h.owner_name}. Contact number: {h.contact_number}\n'
            f'About: {h.description}\n'
            f'Mess / food menu: {meal_list or "No menu items added yet."}\n'
            f'How to book: open the hostel list, choose this hostel and use "Book Room".'
        )
        documents.append(Document(
            page_content=text,
            metadata={'source': f'Hostel: {h.name}', 'type': 'hostel', 'hostel_id': h.id},
        ))

    for m in Menu.objects.filter(hostel__in=hostels).select_related('hostel', 'cook'):
        text = (
            f'Meal / food item: {m.meal_name}\n'
            f'Meal type: {m.meal_type}\n'
            f'Description: {m.description or "-"}\n'
            f'Price: Rs. {m.price}\n'
            f'Served in the mess of: {m.hostel.name}, {m.hostel.location}\n'
            f'Cook: {m.cook.name}'
        )
        documents.append(Document(
            page_content=text,
            metadata={'source': f'Menu: {m.meal_name} - {m.hostel.name}', 'type': 'menu',
                      'menu_id': m.id, 'hostel_id': m.hostel_id},
        ))

    for d in _public_drivers():
        text = (
            f'Cab driver: {d.firstname} {d.lastname}\n'
            f'Location: {d.location or "not given"}\n'
            f'Vehicle: {d.vehicle_model} ({d.vehicle_number})\n'
            f'Seats: up to {d.num_passenger} passengers\n'
            f'Rate: Rs. {d.rate_per_km} per km\n'
            f'How to book: open Cab Service, choose this driver and fill in pickup, destination and time.'
        )
        documents.append(Document(
            page_content=text,
            metadata={'source': f'Cab: {d.firstname} {d.lastname}', 'type': 'driver', 'driver_id': d.id},
        ))
    return documents


# -----------------------------
# Fingerprint: has anything changed since the last build?
# -----------------------------

def current_fingerprint():
    from ..models import Menu

    h = hashlib.sha256()
    hostels = _public_hostels()
    for row in hostels.values_list('id', 'name', 'location', 'room_types', 'facilities',
                                   'price_per_night', 'owner_name', 'contact_number', 'description'):
        h.update(repr(row).encode())
    for row in Menu.objects.filter(hostel__in=hostels).order_by('id').values_list(
            'id', 'meal_name', 'meal_type', 'description', 'price', 'hostel_id', 'cook__name'):
        h.update(repr(row).encode())
    for row in _public_drivers().values_list('id', 'firstname', 'lastname', 'location', 'vehicle_model',
                                             'vehicle_number', 'num_passenger', 'rate_per_km'):
        h.update(repr(row).encode())
    folder = config.data_dir()
    if folder.exists():
        for path in sorted(folder.iterdir()):
            if path.is_file():
                stat = path.stat()
                h.update(f'{path.name}|{stat.st_size}|{stat.st_mtime_ns}'.encode())
    return h.hexdigest()


def saved_fingerprint():
    path = config.vectorstore_dir() / FINGERPRINT_FILE
    try:
        return json.loads(path.read_text())['fingerprint']
    except (OSError, ValueError, KeyError):
        return None


def index_is_stale():
    if not (config.vectorstore_dir() / 'index.faiss').exists():
        return True
    return saved_fingerprint() != current_fingerprint()


# -----------------------------
# Split documents
# -----------------------------

def split_documents(documents):
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=config.CHUNK_SIZE,
        chunk_overlap=config.CHUNK_OVERLAP,
        separators=['\n\n', '\n', '. ', ' ', ''],
    )
    return text_splitter.split_documents(documents)


# -----------------------------
# Create vector database
# -----------------------------

def create_vectorstore(verbose=False):
    """Build and save the FAISS index. Returns a short summary dict."""
    from langchain_community.vectorstores import FAISS

    with _build_lock:
        fingerprint = current_fingerprint()
        file_docs = load_file_documents()
        db_docs = load_database_documents()
        documents = file_docs + db_docs
        if not documents:
            documents = [Document(
                page_content='No hostels or help documents have been added yet.',
                metadata={'source': 'System'},
            )]

        chunks = split_documents(documents)
        if verbose:
            print(f'Files: {len(file_docs)} document(s) / pages')
            print(f'Database: {len(db_docs)} hostel, menu and driver entries')
            print(f'Total chunks: {len(chunks)}')
            print('Creating embeddings (the first run downloads the model)...')

        vectorstore = FAISS.from_documents(chunks, config.get_embeddings())

        folder = config.vectorstore_dir()
        folder.mkdir(parents=True, exist_ok=True)
        vectorstore.save_local(str(folder))
        (folder / FINGERPRINT_FILE).write_text(json.dumps({'fingerprint': fingerprint}))

        from . import retrieval
        retrieval.reset_cache()

        return {'files': len(file_docs), 'database': len(db_docs), 'chunks': len(chunks)}
