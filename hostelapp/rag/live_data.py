"""Up-to-date facts added to the context at question time.

- Live details for the hostels / drivers / meals that retrieval found
  (rooms left, driver availability, average rating, latest reviews).
  These change too often to store in the vector database.
- The logged-in user's own room bookings, cab rides and notifications.
  These are private, so they are never put in the shared vector database.
  Each user only ever sees their own."""

from django.db.models import Avg, Count


def _rating_line(qs):
    stats = qs.aggregate(avg=Avg('rating'), n=Count('id'))
    if not stats['n']:
        return 'No ratings yet.'
    return f"Average rating {stats['avg']:.1f} out of 5 from {stats['n']} review(s)."


def _recent_reviews(qs, limit=2):
    msgs = [f.feedback.strip()[:150] for f in qs.order_by('-created_at')[:limit] if f.feedback and f.feedback.strip()]
    return ('Recent reviews: ' + ' | '.join(f'"{m}"' for m in msgs)) if msgs else ''


def live_details(documents):
    """Short live notes for each hostel / driver / meal in the retrieved documents."""
    from ..models import DriverRegister, Hostel, Menu, UserFeedback

    notes, seen = [], set()
    for doc in documents:
        meta = doc.metadata or {}
        kind = meta.get('type')

        if kind == 'hostel' and ('h', meta.get('hostel_id')) not in seen:
            seen.add(('h', meta.get('hostel_id')))
            h = Hostel.objects.filter(id=meta.get('hostel_id'), is_active=True).first()
            if not h:
                continue
            rooms = f'{h.num_rooms} room(s) left' if h.num_rooms > 0 else 'no rooms available right now'
            fb = UserFeedback.objects.filter(hostel=h)
            notes.append(f'{h.name} ({h.location}): {rooms}. {_rating_line(fb)} {_recent_reviews(fb)}'.strip())

        elif kind == 'driver' and ('d', meta.get('driver_id')) not in seen:
            seen.add(('d', meta.get('driver_id')))
            d = DriverRegister.objects.filter(id=meta.get('driver_id'), is_active=True).first()
            if not d:
                continue
            state = 'available now' if d.status == 'Available' else 'not available right now'
            fb = UserFeedback.objects.filter(cab=d)
            notes.append(f'Driver {d.firstname} {d.lastname}: {state}, Rs. {d.rate_per_km}/km. '
                         f'{_rating_line(fb)} {_recent_reviews(fb)}'.strip())

        elif kind == 'menu' and ('m', meta.get('menu_id')) not in seen:
            seen.add(('m', meta.get('menu_id')))
            m = Menu.objects.filter(id=meta.get('menu_id')).select_related('cook', 'hostel').first()
            if not m:
                continue
            fb = UserFeedback.objects.filter(cook=m.cook)
            notes.append(f'{m.meal_name} at {m.hostel.name}: Rs. {m.price}. Cook {m.cook.name}: {_rating_line(fb)}')
    return notes


def _room_state(status):
    s = (status or '').lower()
    if s == 'accepted':
        return 'accepted by the hostel (you are a resident)'
    if s == 'vacated':
        return 'vacated (finished)'
    return 'waiting for the hostel to accept'


def _ride_state(b):
    s = (b.status or '').lower()
    states = {
        'pending': 'waiting for the driver to accept',
        'accepted': 'accepted by the driver',
        'rejected': 'declined by the driver',
        'in progress': 'ride in progress',
        'cancelled': 'cancelled',
        'completed': 'completed',
    }
    text = states.get(s, s or 'unknown')
    if s == 'completed':
        if b.price is not None:
            text += f', fare Rs. {b.price}'
        text += ', paid' if b.payment == 'paid' else ', payment pending'
    return text


def user_context(user_id):
    """The logged-in user's own hostel, room bookings, rides and notifications."""
    from ..models import CabBooking, Hostel, RoomBooking, User_Register, UserNotification

    user = User_Register.objects.filter(id=user_id).first()
    if not user:
        return ''

    lines = [f'Name: {user.name}. Place: {user.place or "not set"}.']

    current = Hostel.objects.filter(id=user.hostel_id).first() if user.hostel_id and str(user.hostel_id).isdigit() else None
    lines.append(f'Current hostel: {current.name} ({current.location}).' if current else 'Current hostel: none.')

    rooms = RoomBooking.objects.filter(user=user).select_related('hostel').order_by('-booking_date')[:5]
    if rooms:
        lines.append('Room bookings (newest first):')
        for b in rooms:
            lines.append(f'- {b.hostel.name}, {b.room_type}, {b.check_in} to {b.check_out}, '
                         f'{b.num_guests} guest(s): {_room_state(b.status)}.')
    else:
        lines.append('Room bookings: none yet.')

    rides = CabBooking.objects.filter(user=user).select_related('driver').order_by('-booking_date')[:5]
    if rides:
        lines.append('Cab bookings (newest first):')
        for b in rides:
            when = b.pickup_time.strftime('%d %b %Y %I:%M %p') if b.pickup_time else ''
            lines.append(f'- {b.pickup_location} to {b.destination} on {when} with '
                         f'{b.driver.firstname} {b.driver.lastname}: {_ride_state(b)}.')
    else:
        lines.append('Cab bookings: none yet.')

    unread = UserNotification.objects.filter(user=user, is_read=False).order_by('-created_at')
    if unread.exists():
        latest = '; '.join(n.message[:120] for n in unread[:3])
        lines.append(f'Unread notifications ({unread.count()}): {latest}')
    else:
        lines.append('Unread notifications: none.')

    return '\n'.join(lines)
