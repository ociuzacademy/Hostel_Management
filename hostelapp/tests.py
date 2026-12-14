"""Tests for the RAG chatbot.

The real embedding model and Gemini need internet access, so these tests
use a small word-based embedding and a fake Gemini reply instead.
Run with:  python manage.py test hostelapp
"""
import datetime
import hashlib
import json
import math
import re
import shutil
import tempfile
from decimal import Decimal
from pathlib import Path
from unittest import mock

from django.test import Client, TestCase, override_settings
from django.utils import timezone
from langchain_core.embeddings import Embeddings

from .models import (CabBooking, Cook, DriverRegister, Hostel, Menu, RoomBooking, User_Register,
                     UserFeedback, UserNotification)
from .rag import chatbot, ingestion, retrieval


class WordEmbeddings(Embeddings):
    """Tiny stand-in for the MiniLM model: hashed bag of words."""
    size = 256

    def _vec(self, text):
        v = [0.0] * self.size
        for w in re.findall(r'[a-z0-9]+', text.lower()):
            v[int(hashlib.md5(w.encode()).hexdigest(), 16) % self.size] += 1.0
        n = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / n for x in v]

    def embed_documents(self, texts):
        return [self._vec(t) for t in texts]

    def embed_query(self, text):
        return self._vec(text)


HELP_GUIDE = Path(__file__).resolve().parent.parent / 'rag_data' / 'help_guide.md'


class RagTestCase(TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / 'data').mkdir()
        shutil.copy(HELP_GUIDE, self.tmp / 'data' / 'help_guide.md')
        self.settings_override = override_settings(
            RAG_DATA_DIR=self.tmp / 'data', RAG_VECTORSTORE_DIR=self.tmp / 'index', GOOGLE_API_KEY='')
        self.settings_override.enable()
        self.emb = mock.patch('hostelapp.rag.config.get_embeddings', return_value=WordEmbeddings())
        self.emb.start()
        retrieval.reset_cache()
        retrieval._last_stale_check = 0.0

        self.hostel = Hostel.objects.create(
            name='Green Nest Hostel', location='Kochi', room_types='Single, Double, Dormitory', num_rooms=12,
            facilities='WiFi, laundry, hot water, study room', price_per_night=Decimal('450'),
            owner_name='Ravi', contact_number='9000000001', email='green@x.com',
            description='Quiet hostel near the university', password='p', is_active=True, approved='approved')
        self.hidden = Hostel.objects.create(
            name='Secret Stay', location='Goa', room_types='Single', num_rooms=3, facilities='Pool',
            price_per_night=Decimal('900'), owner_name='X', contact_number='1', email='s@x.com',
            description='not active yet', password='p', is_active=False)
        self.cook = Cook.objects.create(hostel=self.hostel, name='Meena', contact_num='9', email='c@x.com',
                                        experties='South Indian', password='p')
        Menu.objects.create(cook=self.cook, hostel=self.hostel, meal_name='Masala Dosa', meal_type='Breakfast',
                            description='crispy dosa with sambar', price=Decimal('40'))
        self.driver = DriverRegister.objects.create(
            firstname='Arun', lastname='K', email='d@x.com', phone='9', location='Kochi',
            vehicle_model='Swift Dzire', vehicle_number='KL07AB1234', license_number='L1', num_passenger=4,
            rate_per_km=Decimal('15'), password='p', status='Available', is_active=True)
        self.user = User_Register.objects.create(name='Asha', email='asha@x.com', phone='1', password='pw1', place='Kochi')
        self.other = User_Register.objects.create(name='Bob', email='bob@x.com', phone='2', password='pw2', place='Goa')

    def tearDown(self):
        self.emb.stop()
        self.settings_override.disable()
        retrieval.reset_cache()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def all_index_text(self):
        store = retrieval.load_vectorstore()
        return '\n'.join(d.page_content for d in store.docstore._dict.values())


class IngestionTests(RagTestCase):
    def test_index_has_guide_active_hostels_menus_and_drivers(self):
        summary = ingestion.create_vectorstore()
        self.assertGreater(summary['chunks'], 3)
        text = self.all_index_text()
        for expected in ['Booking a room', 'Green Nest Hostel', 'Masala Dosa', 'Swift Dzire']:
            self.assertIn(expected, text)
        self.assertNotIn('Secret Stay', text)

    def test_stale_after_hostel_edit_but_not_after_room_count_change(self):
        ingestion.create_vectorstore()
        Hostel.objects.filter(id=self.hostel.id).update(num_rooms=5)  # changes with every booking
        DriverRegister.objects.filter(id=self.driver.id).update(status='Unavailable')
        self.assertFalse(ingestion.index_is_stale())
        Hostel.objects.filter(id=self.hostel.id).update(price_per_night=Decimal('500'))
        self.assertTrue(ingestion.index_is_stale())

    def test_auto_rebuild_on_question(self):
        ingestion.create_vectorstore()
        Menu.objects.create(cook=self.cook, hostel=self.hostel, meal_name='Paneer Biryani', meal_type='Lunch',
                            description='veg biryani', price=Decimal('90'))
        retrieval._last_stale_check = 0.0
        docs = retrieval.retrieve_documents('paneer biryani lunch')
        self.assertTrue(any('Paneer Biryani' in d.page_content for d in docs))


class ChatbotTests(RagTestCase):
    def setUp(self):
        super().setUp()
        ingestion.create_vectorstore()

    def test_hostel_question_gets_live_rooms_and_rating(self):
        UserFeedback.objects.create(user=self.user, hostel=self.hostel, rating=4, feedback='Clean rooms and good food')
        with mock.patch('hostelapp.rag.chatbot.generate_answer', return_value='Yes') as gen:
            _, sources = chatbot.ask_question('Tell me about Green Nest Hostel facilities and WiFi')
        self.assertIn('WiFi', gen.call_args.args[1])
        live = gen.call_args.kwargs['live']
        self.assertIn('12 room(s) left', live)
        self.assertIn('4.0 out of 5', live)
        self.assertIn('Hostel: Green Nest Hostel', sources)

    def test_driver_availability_is_live(self):
        DriverRegister.objects.filter(id=self.driver.id).update(status='Unavailable')
        with mock.patch('hostelapp.rag.chatbot.generate_answer', return_value='ok') as gen:
            chatbot.ask_question('cab driver Swift Dzire rate per km')
        self.assertIn('not available right now', gen.call_args.kwargs['live'])

    def test_user_sees_only_own_bookings_rides_and_notifications(self):
        RoomBooking.objects.create(user=self.user, hostel=self.hostel, user_name='Asha', room_type='Single',
                                   check_in=datetime.date(2026, 12, 20), check_out=datetime.date(2027, 1, 20),
                                   num_guests=1, status='Accepted')
        RoomBooking.objects.create(user=self.other, hostel=self.hostel, user_name='Bob', room_type='Dormitory',
                                   check_in=datetime.date(2026, 12, 22), check_out=datetime.date(2026, 12, 25),
                                   num_guests=7, status='Pending')
        CabBooking.objects.create(user=self.user, driver=self.driver, pickup_location='Hostel', destination='Airport',
                                  pickup_time=timezone.now(), num_passenger=2, num_days=1, status='completed',
                                  price=Decimal('600'), payment='pending')
        UserNotification.objects.create(user=self.user, message='Your booking at Green Nest Hostel has been accepted.')
        User_Register.objects.filter(id=self.user.id).update(hostel_id=str(self.hostel.id))

        with mock.patch('hostelapp.rag.chatbot.generate_answer', return_value='ok') as gen:
            _, sources = chatbot.ask_question('Is my room booking accepted?', user_id=self.user.id)
        account = gen.call_args.kwargs['account']
        self.assertIn('Current hostel: Green Nest Hostel', account)
        self.assertIn('accepted by the hostel', account)
        self.assertIn('fare Rs. 600.00, payment pending', account)
        self.assertIn('Unread notifications (1)', account)
        self.assertNotIn('7 guest', account)
        self.assertIn('Your account', sources)

    def test_fallback_without_api_key_shows_own_booking(self):
        RoomBooking.objects.create(user=self.user, hostel=self.hostel, user_name='Asha', room_type='Single',
                                   check_in=datetime.date(2026, 12, 20), check_out=datetime.date(2027, 1, 20),
                                   num_guests=1, status='Pending')
        answer, _ = chatbot.ask_question('What is my room booking status?', user_id=self.user.id)
        self.assertIn('not available right now', answer)
        self.assertIn('waiting for the hostel to accept', answer)
        self.assertNotIn('**', answer)

    @override_settings(GOOGLE_API_KEY='test-key')
    def test_prompt_sent_to_gemini(self):
        fake_llm = mock.Mock()
        fake_llm.invoke.return_value = mock.Mock(content='Green Nest Hostel costs Rs. 450 per night.')
        with mock.patch('hostelapp.rag.llm.get_llm', return_value=fake_llm):
            answer, _ = chatbot.ask_question('price per night at Green Nest Hostel')
        self.assertEqual(answer, 'Green Nest Hostel costs Rs. 450 per night.')
        prompt_text = fake_llm.invoke.call_args.args[0].to_string()
        self.assertIn('HostelBot', prompt_text)
        self.assertIn('Quiet hostel near the university', prompt_text)

    @override_settings(GOOGLE_API_KEY='test-key')
    def test_gemini_error_falls_back(self):
        fake_llm = mock.Mock()
        fake_llm.invoke.side_effect = RuntimeError('quota exceeded')
        with mock.patch('hostelapp.rag.llm.get_llm', return_value=fake_llm):
            answer, _ = chatbot.ask_question('hostel price')
        self.assertIn('not available right now', answer)


class ChatbotViewTests(RagTestCase):
    def setUp(self):
        super().setUp()
        ingestion.create_vectorstore()

    def post(self, client, question):
        return client.post('/chatbot/ask/', data=json.dumps({'question': question}), content_type='application/json')

    def test_widget_on_home_page_and_answer_endpoint(self):
        self.assertContains(self.client.get('/'), 'HostelBot')
        with mock.patch('hostelapp.rag.chatbot.generate_answer', return_value='We have 1 hostel.'):
            r = self.post(self.client, 'which hostels?')
        self.assertEqual(r.json()['answer'], 'We have 1 hostel.')
        self.assertEqual(len(self.client.session['chat_history']), 2)

    def test_personal_context_only_for_logged_in_users(self):
        r = self.client.post('/login/', {'email': 'asha@x.com', 'password': 'pw1'})
        self.assertContains(r, 'HostelBot')  # widget on the user dashboard
        self.assertEqual(self.client.session['role'], 'user')
        with mock.patch('hostelapp.rag.chatbot.generate_answer', return_value='ok') as gen:
            self.post(self.client, 'my bookings')
        self.assertIn('Asha', gen.call_args.kwargs['account'])

        driver_client = Client()
        driver_client.post('/login/', {'email': 'd@x.com', 'password': 'p'})
        self.assertEqual(driver_client.session['role'], 'driver')
        with mock.patch('hostelapp.rag.chatbot.generate_answer', return_value='ok') as gen:
            self.post(driver_client, 'my bookings')
        self.assertEqual(gen.call_args.kwargs['account'], '')

    def test_logout_link_clears_session(self):
        self.client.post('/login/', {'email': 'asha@x.com', 'password': 'pw1'})
        self.client.get('/login/')  # the Logout button links here
        self.assertNotIn('role', self.client.session)
        with mock.patch('hostelapp.rag.chatbot.generate_answer', return_value='ok') as gen:
            self.post(self.client, 'my bookings')
        self.assertEqual(gen.call_args.kwargs['account'], '')

    def test_validation_rate_limit_and_csrf(self):
        self.assertEqual(self.post(self.client, '  ').status_code, 400)
        with mock.patch('hostelapp.rag.chatbot.generate_answer', return_value='ok'):
            codes = [self.post(self.client, f'question {i}').status_code for i in range(11)]
        self.assertEqual(codes[:10], [200] * 10)
        self.assertEqual(codes[10], 429)
        self.assertEqual(self.post(Client(enforce_csrf_checks=True), 'hello').status_code, 403)
