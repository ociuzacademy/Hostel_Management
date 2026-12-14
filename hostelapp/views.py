from django.http import HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from .models import *
from django.contrib import messages
from django.core.exceptions import ObjectDoesNotExist
from django.contrib.auth import logout
from .utils import *
from django.urls import reverse
import requests
from datetime import timedelta
from django.utils import timezone
# Create your views here.

def index(request):
    return render(request,'index.html')

def user_register(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        email = request.POST.get('email')
        phone = request.POST.get('phone')
        place = request.POST.get('place')
        password = request.POST.get('password')
        cpassword = request.POST.get('cpassword')
        proof = request.FILES.get('proof')

        # Check if email or phone already exists
        if User_Register.objects.filter(email=email).exists():
            txt = """<script>alert("Email is already registered. Please use a different email.");window.history.back();</script>"""
            return HttpResponse(txt)
        
        if User_Register.objects.filter(phone=phone).exists():
            txt = """<script>alert("Phone number is already registered. Please use a different phone number.");window.history.back();</script>"""
            return HttpResponse(txt)

        # Check if passwords match
        if password == cpassword:
            # Save the new user
            User_Register(name=name, email=email, password=password, phone=phone, place=place, proof=proof).save()
            txt = """<script>alert("Registration successful.");window.location='/login/';</script>"""
            return HttpResponse(txt)
        else:
            # Handle password mismatch
            txt = """<script>alert("Passwords do not match. Please try again.");window.history.back();</script>"""
            return HttpResponse(txt)

    return render(request, 'user/user_register.html')


def driver_register(request):
    if request.method=='POST':
        photo=request.FILES.get('photo')
        firstname=request.POST.get('firstname')
        lastname=request.POST.get('lastname')
        email=request.POST.get('email')
        phone=request.POST.get('phone')
        vehicle_image=request.FILES.get('vehicle_image')
        vehicle_model=request.POST.get('vehicle_model')
        vehicle_number=request.POST.get('vehicle_number')
        license_number=request.POST.get('license_number')
        rate_per_km = request.POST.get('rate_per_km')
        num_passenger = request.POST.get('num_passenger')
        password=request.POST.get('password')
        proof = request.FILES.get('proof')
        loc= request.POST.get('location')
        driver=DriverRegister(
            photo=photo,
            firstname=firstname,
            lastname=lastname,
            email=email,
            phone=phone,
            vehicle_image=vehicle_image,
            vehicle_model=vehicle_model,
            vehicle_number=vehicle_number,
            license_number=license_number,
            rate_per_km=rate_per_km,
            num_passenger=num_passenger,
            password=password,
            location=loc,
            proof=proof
        )
        driver.save()
        txt="""<script>alert("Registration successfull ");window.location='/login/';</script>"""
        return HttpResponse(txt)
    return render(request,'cab/driver_register.html')

def login(request):
    # The "Logout" button links to this page, so opening it (or logging in as
    # someone else) clears the old session: id, role and chatbot history.
    request.session.flush()
    if request.method == 'POST':
        email = request.POST.get('email')
        password = request.POST.get('password')
        
        # Check for different user types
        user = User_Register.objects.filter(email=email, password=password,is_active=True).first()
        driver = DriverRegister.objects.filter(email=email, password=password,is_active=True).first()
        hostel = Hostel.objects.filter(email=email, password=password,is_active=True).first()
        cook = Cook.objects.filter(email=email, password=password,is_active=True).first()

        if user:
            request.session['id'] = user.id
            request.session['role'] = 'user'

            hostel_id = user.hostel_id  # Get hostel_id
            booking = RoomBooking.objects.filter(
                user=user.id, 
                hostel_id=hostel_id,
                status='accepted'  # Ensure we get only approved bookings
            ).exclude(status='Vacated').order_by('-booking_date').first()


            return render(request, 'userindex.html', {'bookings': booking, 'hostel_id': hostel_id})
        #     booking = RoomBooking.objects.filter(user_id=user.id).first()
        # #     if booking:
        # #         # Include booking details in the alert
        # #         message = f"Login successful! Your due date is {booking.check_out.strftime('%d-%m-%Y')}."
        # #     else:
        # # # Default message if no booking found
        # #         message = "Login successful! No booking details found."
    
        #     txt = """<script>alert('Login successful!'); window.location='/userindex/';</script>"""

        elif driver:
            request.session['id'] = driver.id
            request.session['role'] = 'driver'
            txt = """<script>alert('Login successful!'); window.location='/driverindex/';</script>"""
            return HttpResponse(txt)

        elif hostel:
            request.session['id'] = hostel.id
            request.session['role'] = 'hostel'
            txt = """<script>alert('Login successful!'); window.location='/hostelindex/';</script>"""
            return HttpResponse(txt)

        elif cook:
            request.session['id'] = cook.id
            request.session['role'] = 'cook'
            txt = """<script>alert('Login successful!'); window.location='/cookindex/';</script>"""
            return HttpResponse(txt)
        
        elif email =='admin@gmail.com' and password == 'admin':
            request.session['role'] = 'admin'
            txt = """<script>alert('Login successful!'); window.location='/adminindex/';</script>"""
            return HttpResponse(txt)

        # Failed login
        txt = """<script>alert('Invalid credentials, please try again!'); window.location='';</script>"""
        return HttpResponse(txt)

    return render(request, 'login.html')




from django.shortcuts import render
from django.http import JsonResponse
def userindex(request):
    user_id = request.session.get('id')
    user = User_Register.objects.get(id=user_id)
    booking = RoomBooking.objects.filter(user_id=user_id).first()

    # Get the search query
    search_query = request.GET.get('search', '')

    # Filter hostels based on search query (case-insensitive search)
    hostels = Hostel.objects.filter(name__icontains=search_query, is_active=True, approved='approved')

    # If it's an AJAX request, return JSON response
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        hostel_data = list(hostels.values('id', 'name', 'location', 'price_per_night', 'image'))
        return JsonResponse({'hostels': hostel_data})

    return render(request, 'userindex.html', {'bookings': booking, 'hostel_id': user.hostel_id, 'hostels': hostels})

def cabservice(request):
    user_id = request.session.get('id')
    print("User ID:", user_id)
    
    # Get the driver ID from the query parameters
    driver_id = request.GET.get('driver_id')
    if not driver_id and request.method == 'POST':
        driver_id = request.POST.get('driver_id')  # Get driver_id from POST if available
    print("Driver ID:", driver_id)

    cab = DriverRegister.objects.filter(id=driver_id).first()  # Get the driver

    if request.method == 'POST':
        pickup_location = request.POST.get('pickup_location')
        destination = request.POST.get('destination')
        pickup_time = request.POST.get('pickup_time')
        num_passenger = request.POST.get('num_passenger')
        num_days = request.POST.get('num_days')

        user = User_Register.objects.filter(id=user_id).first()
        driver = DriverRegister.objects.filter(id=driver_id).first()
        
        if user and driver:
            # Print the values being saved

            # Create booking using the actual user and driver instances
            booking = CabBooking(
                user=user,
                driver=driver,
                pickup_location=pickup_location,
                destination=destination,
                pickup_time=pickup_time,
                num_passenger=num_passenger,
                num_days=num_days
            )
            try:
                booking.save()  # Save the booking
                print("Booking saved successfully:", booking)
                return redirect('cabservice?driver_id=' + str(driver_id))  # Redirect to cab service page with driver_id
            except Exception as e:
                print("Error saving booking:", e)
        else:
            print("Invalid user or driver.")

    # Fetch all bookings for the user to display in the booking history
    booking_history = CabBooking.objects.filter(user_id=user_id).all()
    
    return render(request, 'user/cabservice.html', {
        'cab': cab,
        'booking_history': booking_history,
        'driver_id': driver_id  # Pass the driver's ID to the template
    })                                                                            

def driver_list(request):
    drivers = DriverRegister.objects.filter(status='Available')
    return render(request, 'user/driver_list.html', {'drivers': drivers})

def driver_details(request):
    driver_id = request.GET.get('driver_id')
    drivers = DriverRegister.objects.filter(id=driver_id)
    return render(request, 'user/driver_details.html', {'drivers': drivers})

def driver_bookings(request):
    driver_id = request.session.get('id')
    bookings = CabBooking.objects.filter(driver_id=driver_id)
    return render(request,'cab/driver_bookings.html',{'bookings':bookings})

def approve_booking(request):
    bid=request.GET.get('id')
    booking = CabBooking.objects.filter(id=bid).update(status='accepted')
    print(booking)
    return redirect('driver_bookings')

def reject_booking(request):
    bid=request.GET.get('id')
    booking = CabBooking.objects.get(id=bid)
    booking.status = 'rejected'
    booking.save()
    user = booking.user
    message = 'Your booking got declined'
    UserNotification.objects.create(user=user, message=message)
    return redirect('driver_bookings')


def manage_booking(request):
    bid=request.GET.get('id')
    booking=CabBooking.objects.get(id=bid)
    return render(request,'cab/manage_booking.html',{'booking':booking})

def start_ride(request):
    bid=request.GET.get('id')
    CabBooking.objects.filter(id=bid).update(status='In Progress')
    messages.success(request, "Ride has started successfully!")
    return redirect(request.META.get('HTTP_REFERER', '/'))

def complete_ride(request):
    bid=request.GET.get('id')
    booking=CabBooking.objects.filter(id=bid).update(status='completed')
    messages.success(request, "Ride has been completed successfully!")
    return redirect(request.META.get('HTTP_REFERER', '/'))

def cancel_booking(request):
    bid=request.GET.get('id')
    booking=CabBooking.objects.filter(id=bid).update(status='cancelled')
    messages.success(request, "Booking has been cancelled successfully!")
    return redirect('driver_bookings')

def manage_profile(request):
    driver_id=request.session.get('id')
    print("Driver ID:", driver_id)
    driver=DriverRegister.objects.get(id=driver_id)
    if request.method =="POST":
        driver.photo=request.FILES.get('photo') 
        driver.firstname=request.POST.get('firstname')
        driver.lastname=request.POST.get('lastname')
        driver.phone=request.POST.get('phone')
        driver.vehicle_image=request.FILES.get('vehicle_image')
        driver.vehicle_model=request.POST.get('vehicle_model')
        driver.vehicle_number=request.POST.get('vehicle_number')
        driver.license_number=request.POST.get('license_number')
        driver.password=request.POST.get('password')
        driver.save()

        availability = request.POST.get('availability')
        if availability == 'available':
            driver.status = True
        elif availability == 'unavailable':
            driver.status = False
        driver.save()
        return redirect('manage_profile')

    return render(request, 'cab/manage_profile.html', {'driver': driver})

def service_schedule(request):
    driver_id = request.session.get('id')
    print("Driver ID:", driver_id)

    if driver_id is None:
        # If the driver ID is not in the session, return an empty list of bookings
        print("Driver ID is not set in the session.")
        bookings = []  # No bookings to show
    else:
        # Fetching all bookings for the driver
        bookings = CabBooking.objects.filter(driver_id=driver_id).order_by('booking_date')
        print("Bookings found:", bookings)

    return render(request, 'cab/service_schedule.html', {'bookings': bookings})


def update_booking_status(request):
    bid=request.GET.get('id')
    if request.method == 'POST':
        status = request.POST.get('status')
        booking = CabBooking.objects.get(id=bid)
        booking.status = status
        booking.save()
    return redirect('service_schedule')

def user_profile_manage(request):
    user_id=request.session.get('id')
    print("User ID:", user_id)
    user=User_Register.objects.get(id=user_id)
    if request.method=='POST':
        user.name=request.POST.get('name')
        user.email=request.POST.get('email')
        user.phone=request.POST.get('phone')
        user.place=request.POST.get('place')
        user.password=request.POST.get('password')
        user.save()
        messages.success(request, "Profile updated successfully!")
        return redirect('user_profile_manage')  
    return render(request,'user/user_profile_manage.html',{'user':user})

def user_bookings(request):
    user_id=request.session.get('id')
    print("User ID:", user_id)
    bookings=CabBooking.objects.filter(user_id=user_id)
    return render(request, 'user/user_bookings.html', {'bookings': bookings})

def booking_details(request):
    bid=request.GET.get('id')
    booking=CabBooking.objects.get(id=bid)
    return render(request,'user/booking_details.html',{'booking':booking})

# def hostel_list(request):
#     hostels=Hostel.objects.filter(is_active=True)
#     return render(request,'hostel/hostel_list.html',{'hostels':hostels})

def user_view_hostel(request):
    hostels = Hostel.objects.filter(is_active=True)
    return render(request,'user/hostel_list.html',{'hostels':hostels})

# def admin_hostel_list(request):
#     hostels=Hostel.objects.filter()
#     return render(request,'hostel/hostel_list.html',{'hostels':hostels})

def hostel_register(request):
    if request.method=='POST':
        name=request.POST.get('name')
        location=request.POST.get('location')
        room_types = request.POST.get('room_types')
        num_room= request.POST.get('num_rooms')
        facilities = request.POST.get('facilities')
        price_per_night = request.POST.get('price_per_night')
        owner_name = request.POST.get('owner_name')
        contact_number = request.POST.get('contact_number')
        email = request.POST.get('email')
        description = request.POST.get('description')
        image=request.FILES.get('image')
        password=request.POST.get('password')

        hostel=Hostel(
            name=name,
            location=location,
            room_types=room_types,
            num_rooms=num_room,
            facilities=facilities,
            price_per_night=price_per_night,
            owner_name=owner_name,
            contact_number=contact_number,
            email=email,
            description=description,
            image=image,
            password=password
        )
        hostel.save()
        return redirect('login')
    return render(request,'hostel/hostel_register.html')


def hostel_details(request):
    hid=request.GET.get('id')
    hostel= Hostel.objects.filter(id=hid).first()
    return render(request,'hostel/hostel_details.html',{'hostel':hostel})

def admin_hostel_details(request):
    hid=request.GET.get('id')
    hostel= Hostel.objects.filter(id=hid).first()
    return render(request,'admin/view_hostel_details.html',{'hostel':hostel})

def book_room(request):
    user_id = request.session.get('id')  # Get the user ID from the session
    hostel_id = request.GET.get('id')   # Get the hostel ID from the GET parameter
    user = User_Register.objects.filter(id=user_id).first()
    hostel = Hostel.objects.filter(id=hostel_id).first()

    if not user or not hostel:
        return HttpResponse("<script>alert('Invalid user or hostel!');window.location='/hostel_list/';</script>")

    # Convert room types from string to list
    room_types_list = [type.strip() for type in hostel.room_types.split(',') if type.strip()]

    if request.method == 'POST':
        user_name = request.POST.get('user_name')
        room_type = request.POST.get('room_type')
        check_in = request.POST.get('check_in')
        check_out = request.POST.get('check_out')
        num_guests = request.POST.get('num_guests')

        # Ensure there are rooms available
        if hostel.num_rooms > 0:
            # Create the booking record
            booking = RoomBooking(
                user=user,
                hostel=hostel,
                user_name=user_name,
                room_type=room_type,
                check_in=check_in,
                check_out=check_out,
                num_guests=num_guests
            )
            booking.save()

            # Update the number of rooms in the hostel
            hostel.num_rooms -= int(num_guests)
            hostel.save()

            txt = """<script>alert("Room successfully booked...");window.location='/user_view_hostel/';</script>"""
            return HttpResponse(txt)
        else:
            txt = """<script>alert("No rooms available!");window.location='/user_view_hostel/';</script>"""
            return HttpResponse(txt)

    return render(request, 'hostel/room_booking.html', {'hostel': hostel, 'room_types': room_types_list})


def add_cook(request):
    hostel_id = request.session.get('id')
    hostel = Hostel.objects.filter(id=hostel_id).first()
    
    if request.method == 'POST':
        name = request.POST.get('name')
        contact_num = request.POST.get('contact_num')
        email = request.POST.get('email')
        experties = request.POST.get('experties')
        password = request.POST.get('password')
        proof = request.FILES.get('proof')
        # Check for existing cook with the same email
        if Cook.objects.filter(email=email).exists():
            txt = """<script>alert("Email is already registered for a cook. Please use a different email.");window.history.back();</script>"""
            return HttpResponse(txt)

        # Check for existing cook with the same contact number
        if Cook.objects.filter(contact_num=contact_num).exists():
            txt = """<script>alert("Contact number is already registered for a cook. Please use a different contact number.");window.history.back();</script>"""
            return HttpResponse(txt)

        # Save the cook record if validations pass
        cook = Cook(
            hostel=hostel,
            name=name,
            contact_num=contact_num,
            email=email,
            experties=experties,
            password=password,
            proof=proof
        )
        cook.save()

        txt = """<script>alert("Cook successfully added.");window.location='/add_cook/';</script>"""
        return HttpResponse(txt)

    return render(request, 'hostel/add_cook.html')


def manage_menu(request):
    cook_id = request.session.get('id')
    print("Cook ID",cook_id)
    cook = Cook.objects.filter(id=cook_id).first()
    if request.method == 'POST':
        meal_name = request.POST.get('meal_name')
        meal_type = request.POST.get('meal_type')
        price = request.POST.get('price')
        description=request.POST.get('description')
        hostel = cook.hostel
        print(hostel)
        menu = Menu(
            cook=cook,
            hostel_id=hostel.id,
            meal_name=meal_name,
            meal_type=meal_type,
            description=description,
            price=price,
        )
        menu.save()
        messages.success(request, "Menu item successfully added.")
        return redirect('manage_menu')
    return render(request, 'cook/manage_menu.html')

def update_menu_item(request):
    # Fetch the menu item to update
    menu = request.GET.get('id')
    cook = request.session.get('id')
    print(menu)
    print(cook)
    menu_item = Menu.objects.get(id=menu,cook_id=cook)

    if request.method == 'POST':
        # Get data from the form
        meal_name = request.POST.get('meal_name')
        meal_type = request.POST.get('meal_type')
        description = request.POST.get('description', '')

        try:
            # Update menu item fields
            menu_item.meal_name = meal_name
            menu_item.meal_type = meal_type
            menu_item.description = description
            menu_item.save()

            # Success message and redirect
            messages.success(request, "Menu item updated successfully.")
            return redirect('cook_menu')  # Replace with your menu list view name
        except ValueError:
            # Handle invalid price input
            messages.error(request, "Invalid price value. Please enter a valid number.")

    # Render the update template
    return render(request, 'cook/update_menu.html', {'menu_item': menu_item})

def delete_menu_item(request):
    # Fetch the menu item to delete
    menu = request.GET.get('id')
    cook = request.session.get('id')
    print(menu)
    print(cook)
    menu_item = Menu.objects.get(id=menu,cook_id=cook)

    menu_item.delete()
    messages.success(request, "Menu item deleted successfully.")
    return redirect('cook_menu')  # Replace with your menu list view name

    # Render the delete confirmation template
    # return render(request, 'cook/cook_menu.html', {'menu_item': menu_item})

def hostel_menu(request):
    hostel_id = request.session.get('id')
    print(hostel_id)
    hostel = Hostel.objects.filter(id=hostel_id).first()
    menu_items = Menu.objects.filter(hostel=hostel)
    menu={
        'hostel': hostel, 
        'menu_items': menu_items
    }
    return render(request, 'hostel/hostel_menu.html', {'menu':menu})

def cook_menu(request):
    cook_id= request.session.get('id')
    cook= Cook.objects.filter(id=cook_id).first()
    menu_items = Menu.objects.filter(cook=cook)
    menu={
        'cook':cook, 
        'menu_items': menu_items
    }
    return render(request, 'cook/cook_menu.html', {'menu':menu})

# def driverindex(request):
#     return render(request,'driverindex.html')
def driverindex(request):
    driver_id = request.session.get('id')  # Fetch logged-in driver's ID
    driver = DriverRegister.objects.get(id=driver_id)  # Get driver's data
    return render(request, 'driverindex.html', {'driver':driver})

from django.shortcuts import render, get_object_or_404
from django.http import HttpResponse
from .models import Hostel, HostelNotification

def hostelindex(request):
    hostel_id = request.session.get('id')
    
    if not hostel_id:
        return HttpResponse("Hostel ID not found in session.", status=400)
    
    # Retrieve the hostel object using the hostel_id from the session
    hostel = get_object_or_404(Hostel, id=hostel_id)
    
    # Fetch notifications for the hostel
    notifications = HostelNotification.objects.filter(hostel_id=hostel_id).order_by('-created_at')
    
    # Render the template with the hostel and notifications context
    return render(request, 'hostelindex.html', {'notifications': notifications, 'hostel': hostel})


def cookindex(request):
    return render(request,'cookindex.html')





def view_cook_and_menu(request):
    user_id = request.session.get('id')
    if not user_id:
        # If user_id is not in session, return an error message
        return render(request, 'user/view_cook_and_menu.html', {'error': 'User not logged in or session expired.'})
    
    # Retrieve the user and their hostel
    user = get_object_or_404(User_Register, id=user_id)
    hostel = user.hostel_id  # Get the hostel the user belongs to
    
    # Fetch cooks and menus for the user's hostel
    cooks = Cook.objects.filter(hostel=hostel)
    cook_menus = {}
    
    for cook in cooks:
        menus = Menu.objects.filter(cook=cook, hostel=hostel)
        cook_menus[cook] = menus

    # Pass context data to the template
    context = {
        'hostel': hostel,
        'cook_menus': cook_menus,
    }

    return render(request, 'user/view_cook_and_menu.html', context)
   


def adminindex(request):
    return render(request, 'adminindex.html')

def admin_view_users(request):
    users = User_Register.objects.all()
    return render(request, 'admin/view_user.html', {'users': users})

def approve_user(request):
    user_id = request.GET.get('id')
    user = User_Register.objects.get(id=user_id)
    user.status = 'approved'
    user.save()
    messages.success(request, f'User {user.name} approved successfully.')
    return redirect('admin_view_users')

def activate_user(request):
    user_id = request.GET.get('id')
    user = User_Register.objects.get(id=user_id)
    user.is_active = True
    user.save()
    messages.success(request, f'User {user.name} activated successfully.')
    return redirect('admin_view_users')

def deactivate_user(request):
    user_id = request.GET.get('id')
    user = User_Register.objects.get(id=user_id)
    user.is_active = False
    user.save()
    messages.success(request, f'User {user.name} deactivated successfully.')
    return redirect('admin_view_users')

def admin_deactivate_user(request):
    user_id = request.GET.get('id')
    user  = User_Register.objects.get(id=user_id)
    user.status = 'deactivated'
    user.save()
    return redirect('admin_view_users')


def admin_view_hostels(request):
    hostel = Hostel.objects.all()
    return render(request,'admin/view_hostel.html',{'hostel':hostel})

def admin_activate_hostel(request):
    hostel_id = request.GET.get('id')
    hostel = Hostel.objects.get(id=hostel_id)
    hostel.is_active = True
    hostel.save()
    messages.success(request, f'Hostel {hostel.name} activated successfully.')
    HostelNotification.objects.create(hostel_id=hostel_id,message='admin activated your account')
    return redirect('admin_view_hostel')

def amdin_deactivate_hostel(request):
    hostel_id = request.GET.get('id')
    hostel = Hostel.objects.get(id=hostel_id)
    hostel.is_active = False
    hostel.save()
    messages.success(request, f'Hostel {hostel.name} deactivated successfully.')
    HostelNotification.objects.create(hostel_id=hostel_id,message='admin deactivated your account')
    return redirect('admin_view_hostel')


def admin_approve_hostels(request):
    hostel_id = request.GET.get('id')
    hostel =  Hostel.objects.get(id=hostel_id)
    hostel.approved = 'approved'
    hostel.save()
    messages.success(request, f'Hostel {hostel.name} approved successfully.')
    HostelNotification.objects.create(hostel_id=hostel_id,message='admin approved your account')
    return redirect('admin_view_hostel')

def admin_update_hostel(request):
    hostel_id = request.GET.get('id')
    hostel = Hostel.objects.get(id=hostel_id)
    if request.method == 'POST':
        hostel.name = request.POST.get('name')
        hostel.name = request.POST.get('name')
        hostel.location = request.POST.get('location')
        hostel.room_types = request.POST.get('room_types')
        hostel.num_rooms = request.POST.get('num_rooms')
        hostel.facilities = request.POST.get('facilities')
        hostel.price_per_night = request.POST.get('price_per_night')
        hostel.owner_name = request.POST.get('owner_name')
        hostel.contact_number = request.POST.get('contact_number')
        hostel.email = request.POST.get('email')
        hostel.description = request.POST.get('description') # Checkbox input

        # Handle image upload if there’s a new image
        if 'image' in request.FILES:
            hostel.image = request.FILES['image']
        
        hostel.save()
        return redirect('view_hostel')
    return render(request, 'admin/update_hostel.html', {'hostel': hostel})


def admin_remove_hostel(request):
    hostel_id = request.GET.get('id')
    hostel = Hostel.objects.get(id=hostel_id)
    hostel.delete()
    return redirect('view_hostel')


def admin_view_cab(request):
    cab = DriverRegister.objects.all()
    return render(request,'admin/view_drivers.html',{'cab':cab})

def admin_activate_driver(request):
    driver_id = request.GET.get('id')
    driver = DriverRegister.objects.get(id=driver_id)
    if driver.is_active == True:
        driver.is_active = False
        driver.save()
        messages.success(request, f'Hostel {driver.firstname} Deactivated successfully.')
        DriverNotification.objects.create(message='Admin deactivated your account',driver_id=driver_id)
        return redirect('admin_view_driver')
    else:
        driver.is_active = True
        driver.save()
        messages.success(request, f'Hostel {driver.firstname} activated successfully.')
        DriverNotification.objects.create(message='Admin activated your account',driver_id=driver_id)
        return redirect('admin_view_driver')
    
def admin_approve_drivers(request):
    driver_id = request.GET.get('id')
    driver =  DriverRegister.objects.get(id=driver_id)
    driver.approved = 'approved'
    driver.save()
    messages.success(request, f'Hostel {driver.name} approved successfully.')
    HostelNotification.objects.create(hostel_id=driver_id,message='admin approved your account')
    return redirect('admin_view_driver')


def admin_view_cook(request):
    cook = Cook.objects.all()
    return render(request,'admin/view_cook.html',{'cook':cook})


def admin_view_menu(request):
    cook_id = request.GET.get('id')
    menu = Menu.objects.filter(cook_id=cook_id)
    return render(request,'admin/admin_view_menu.html',{'menu':menu})




def User_Hostel_Feedback(request):
    user_id = request.session.get('id')
    hostel_id = request.GET.get('id')
    print(user_id)
    print(hostel_id)

    if request.method == 'POST':
        rating = request.POST.get('rating')
        feedback = request.POST.get('feedback')

        UserFeedback(rating=rating,feedback=feedback,user_id=user_id,hostel_id=hostel_id).save()
        txt="""<script>alert("feedback uiploaded...");window.location='/user_hostel_feedback/';</script>"""
        return HttpResponse(txt)
    return render(request,'user/user_hostel_feedback.html')

def hostel_view_user_feedback(request):
    hostel_id = request.session.get('id')
    feedback = UserFeedback.objects.filter(hostel_id=hostel_id)
    feedback_with_stars = []

    # Iterate through feedback and add a 'stars' list for each feedback
    for f in feedback:
        stars = ['⭐'] * f.rating  # Create a list of stars based on the rating
        feedback_with_stars.append({'feedback': f, 'stars': stars})

    return render(request, 'hostel/view_feedback.html', {'feedback_with_stars': feedback_with_stars})

def user_driver_feedback(request):
    user_id = request.session.get('id')
    driver_id = request.GET.get('driver_id')
    print(user_id)
    print(driver_id)

    if request.method == 'POST':
        rating = request.POST.get('rating')
        feedback = request.POST.get('feedback')

        UserFeedback(rating=rating,feedback=feedback,user_id=user_id,cab_id=driver_id).save()
        txt="""<script>alert("feedback uiploaded...");window.location='/user_hostel_feedback/';</script>"""
        return HttpResponse(txt)
    return render(request,'user/user_hostel_feedback.html')

def driver_view_user_feedback(request):
    cab_id = request.session.get('id')
    print(cab_id)
    feedback = UserFeedback.objects.filter(cab_id=cab_id)
    print("Feedback QuerySet:", feedback)
    feedback_with_stars = []

    # Iterate through feedback and add a 'stars' list for each feedback
    for f in feedback:
        stars = ['⭐'] * f.rating  # Create a list of stars based on the rating
        feedback_with_stars.append({'feedback': f, 'stars': stars})

    return render(request, 'cab/view_feedback.html', {'feedback_with_stars': feedback_with_stars})

def user_cook_feedback(request):
    user_id = request.session.get('id')
    user = User_Register.objects.get(id=user_id)
    cook = Cook.objects.filter(hostel_id=user.hostel_id).first()  # Get the first Cook object
    
    if not cook:
        txt = """<script>alert("No cook found for this hostel.");window.location='/';</script>"""
        return HttpResponse(txt)
    
    if request.method == 'POST':
        rating = request.POST.get('rating')
        feedback = request.POST.get('feedback')

        # Create and save the feedback
        UserFeedback.objects.create(rating=rating, feedback=feedback, user_id=user_id, cook=cook)
        txt = """<script>alert("Feedback uploaded...");window.location='/user_cook_feedback/';</script>"""
        return HttpResponse(txt)

    return render(request, 'user/user_cook_feedback.html')


def cook_view_user_feedback(request):
    cook_id = request.session.get('id')
    feedback = UserFeedback.objects.filter(cook_id=cook_id)
    feedback_with_stars = []

    # Iterate through feedback and add a 'stars' list for each feedback
    for f in feedback:
        stars = ['⭐'] * f.rating  # Create a list of stars based on the rating
        feedback_with_stars.append({'feedback': f, 'stars': stars})

    return render(request, 'cook/view_feedback.html', {'feedback_with_stars': feedback_with_stars})



def driver_availability(request):
    driver_id = request.session.get('id')
    try:
        driver = DriverRegister.objects.get(id=driver_id)
        if driver.status == 'Available':
            driver.status = 'Unavailable'
            driver.save()
            return HttpResponseRedirect(request.META.get('HTTP_REFERER', '/'))
        else:
            driver.status = 'Available'
            driver.save()
            return HttpResponseRedirect(request.META.get('HTTP_REFERER', '/'))
    except DriverRegister.DoesNotExist:
        return HttpResponse("Driver not found", status=404)



# def admin_send_notification(request):
#     if request.method == 'POST':
#         message = request.POST.get('message')
#         send_to_all_users = 'send_to_all_users' in request.POST
#         send_to_all_drivers = 'send_to_all_drivers' in request.POST
#         send_to_all_hostels = 'send_to_all_hostels' in request.POST
#         send_to_all_cooks = 'send_to_all_cooks' in request.POST

#         # Create notification instance for each selected group or individual
#         if send_to_all_users:
#             Notification.objects.create(message=message, send_to_all_users=True)
#         if send_to_all_drivers:
#             Notification.objects.create(message=message, send_to_all_drivers=True)
#         if send_to_all_hostels:
#             Notification.objects.create(message=message, send_to_all_hostels=True)
#         if send_to_all_cooks:
#             Notification.objects.create(message=message, send_to_all_cooks=True)

#         # Send to individual recipients if selected
#         user_id = request.POST.get('user')
#         driver_id = request.POST.get('driver')
#         hostel_id = request.POST.get('hostel')
#         cook_id = request.POST.get('cook')

#         if user_id:
#             user = User_Register.objects.get(id=user_id)
#             Notification.objects.create(message=message, user=user)
#         if driver_id:
#             driver = DriverRegister.objects.get(id=driver_id)
#             Notification.objects.create(message=message, driver=driver)
#         if hostel_id:
#             hostel = Hostel.objects.get(id=hostel_id)
#             Notification.objects.create(message=message, hostel=hostel)
#         if cook_id:
#             cook = Cook.objects.get(id=cook_id)
#             Notification.objects.create(message=message, cook=cook)

#         return redirect('notification_success')  # Redirect to success page

#     users = User_Register.objects.all()
#     drivers = DriverRegister.objects.all()
#     hostels = Hostel.objects.all()
#     cooks = Cook.objects.all()
#     return render(request, 'admin/send_notification.html', {
#         'users': users,
#         'drivers': drivers,
#         'hostels': hostels,
#         'cooks': cooks,
#     })








def hostel_view_cooks(request):
    id=request.session.get('id')
    cook = Cook.objects.filter(hostel_id=id)
    return render(request,'hostel/view_cook.html',{'cook':cook})

def hostel_activate_cook(request):
    cook_id = request.GET.get('id')
    cook = Cook.objects.get(id=cook_id)
    cook.is_active = True
    cook.save()
    messages.success(request, f'User {cook.name} activated successfully.')
    return redirect('hostel_view_cook')

def hostel_deactivate_cook(request):
    cook_id = request.GET.get('id')
    cook = Cook.objects.get(id=cook_id)
    cook.is_active = False
    cook.save()
    messages.success(request, f'User {cook.name} deactivated successfully.')
    return redirect('hostel_view_cook')

def hostel_view_bookings(request):
    hostel_id = request.session.get('id')
    bookings = RoomBooking.objects.filter(hostel_id=hostel_id,status='pending'or'Pending').order_by('booking_date')
    return render (request,'hostel/view_room_bookings.html',{'bookings':bookings})

# def hostel_accept_booking(request):
#     hostel_id = request.session.get('id')
#     b_id = request.GET.get('id')
#     if not hostel_id or not b_id:
#         messages.error(request, "Invalid booking details.")
#         return redirect('view_room_bookings')

#     try:
#         # Fetch the RoomBooking instance
#         booking = RoomBooking.objects.get(id=b_id, hostel_id=hostel_id)

#         # Update booking status
#         booking.status = 'accepted'
#         booking.save()

#         # Update the user's hostel ID
#         buser = booking.user
#         buser.hostel_id = hostel_id
#         buser.save()

#         # Notify the user about successful acceptance
#         messages.success(request, "Booking accepted successfully.")

#         message = 'hostel accepted booking'
#         UserNotification.objects.create(message=message,user=buser)

#     except RoomBooking.DoesNotExist:
#         # Handle case where the booking does not exist
#         messages.error(request, "Booking does not exist.")
#     except Exception as e:
#         # Handle unexpected errors
#         messages.error(request, f"An unexpected error occurred: {e}")

#     # Redirect to the bookings view page
#     return redirect('hostel_view_bookings')


def hostel_accept_booking(request):
    hostel_id = request.session.get('id')
    b_id = request.GET.get('id')
    if not hostel_id or not b_id:
        messages.error(request, "Invalid booking details.")
        return redirect('view_room_bookings')

    try:
        # Fetch the RoomBooking instance
        booking = RoomBooking.objects.get(id=b_id, hostel_id=hostel_id)

        # Update the booking status to 'Accepted'
        booking.status = 'Accepted'
        booking.save()

        # Update the user's hostel ID
        user = booking.user
        user.hostel_id = hostel_id
        user.save()

        # Notify the user about successful acceptance
        messages.success(request, "Booking accepted successfully.")
        UserNotification.objects.create(
            message=f"Your booking at {booking.hostel.name} has been accepted.",
            user=user
        )

    except RoomBooking.DoesNotExist:
        messages.error(request, "Booking does not exist.")
    except Exception as e:
        messages.error(request, f"An unexpected error occurred: {e}")

    return redirect('hostel_view_bookings')

def vacate_booking(request, booking_id):
    try:
        # Fetch the RoomBooking instance
        booking = RoomBooking.objects.get(id=booking_id)

        # Update the booking status to 'Vacated'
        booking.status = 'Vacated'
        booking.save()

        # Update the user's hostel_id to None
        user = booking.user
        user.hostel_id = None
        user.save()

        # Notify the user about the vacate action
        messages.success(request, f"User {user.name} has been vacated successfully.")
        UserNotification.objects.create(
            message=f"Your booking at {booking.hostel.name} has been vacated.",
            user=user
        )
    except RoomBooking.DoesNotExist:
        messages.error(request, "Booking does not exist.")
    except Exception as e:
        messages.error(request, f"An unexpected error occurred: {e}")

    # Redirect to room booking history or relevant page
    return redirect('hostel_view_hostelers')


# def hostel_view_hostelers(request):
#     hostel_id = request.session.get('id')
#     hostelers = User_Register.objects.filter(id=hostel_id)
#     return render(request,'hostel/view_hostelers.html',{'hostelers':hostelers})

def hostel_view_hostelers(request):
    hostel_id = request.session.get('id')
    
    # Filter RoomBooking for the current hostel
    room_bookings = RoomBooking.objects.filter(hostel_id=hostel_id,status='accepted')
    
    # Get the users from these room bookings
    hostelers = User_Register.objects.filter(id__in=room_bookings.values('user_id'))

    # Prepare data for each user with total number of guests and booking ID
    hostelers_with_guests = []
    for user in hostelers:
        # Calculate total number of guests for each user
        total_guests = room_bookings.filter(user=user).aggregate(total_guests=models.Sum('num_guests'))['total_guests']
        
        # Get the booking ID for the user (assuming there's only one booking per user for the current hostel)
        booking_id = room_bookings.filter(user=user).first().id if room_bookings.filter(user=user).exists() else None
        
        hostelers_with_guests.append({
            'user': user,
            'total_guests': total_guests if total_guests else 0,
            'booking_id': booking_id
        })

    return render(request, 'hostel/view_hostelers.html', {'hostelers_with_guests': hostelers_with_guests})

def cook_notify_residents(request):
    cook_id = request.session.get('id')
    cook = Cook.objects.get(id=cook_id)
    users = User_Register.objects.filter(hostel_id=cook.hostel.id)

    message = 'food readyy'
    for user in users:
        UserNotification.objects.create(user=user, message=message)

    return redirect('cookindex')

def user_view_notifications(request):
    user_id = request.session.get('id')
    notifications = UserNotification.objects.filter(user_id=user_id).order_by('-created_at')
    unread_count = UserNotification.objects.filter(user_id=user_id, is_read=False).count()
    return render(request, 'user/user_view_notifications.html', {
        'notifications': notifications,
        'unread_count': unread_count
    })

def Hostel_view_notifications(request):
    hostel_id = request.session.get('id')
    notifications = HostelNotification.objects.filter(created_at__gte=now() - timedelta(days=1))
    return HttpResponseRedirect(request.META.get('HTTP_REFERER', '/'),{'notifications':notifications})

def cook_view_notifications(request):
    cook_id = request.session.get('id')
    notifications = CookNotification.objects.filter(cook_id=cook_id).order_by('-created_at')
    unread_count = CookNotification.objects.filter(cook_id=cook_id, is_read=False).count()
    return render(request, 'cook/cook_view_notifications.html', {
        'notifications': notifications,
        'unread_count': unread_count
    })

def driver_view_notifications(request):
    driver_id = request.session.get('id')
    notifications = DriverNotification.objects.filter(driver_id=driver_id).order_by('-created_at')
    return render(request,'cab/driver_view_notifications.html',{'notifications':notifications})



# def update_distance(request):
#     # Fetch the booking to update
#     booking_id = request.GET.get('id')
#     user_id = request.GET.get('id')
#     driver_id = request.session.get('id')
#     driver=DriverRegister.objects.get(id=driver_id)
#     booking = CabBooking.objects.get(id=booking_id)

#     if request.method == 'POST':
#         try:
#             # Get the distance input and update the booking
#             distance = float(request.POST.get('distance'))
#             booking.distance = distance
#             booking.price = distance*driver.r # Calculate price based on distance
#             booking.status = 'completed'  # Optionally mark as completed
#             booking.save()

#             # Redirect with success message
#             messages.success(request, "Distance and price updated successfully.")
#             return redirect('driverindex')
#         except (ValueError, TypeError):
#             # Handle invalid input
#             messages.error(request, "Invalid distance value. Please enter a valid number.")
    
#     # Render the update_distance template
#     return render(request, 'cab/update_distance.html', {'booking': booking})
from decimal import Decimal, InvalidOperation
from django.contrib import messages
from django.shortcuts import render, redirect
from .models import CabBooking, DriverRegister

def update_distance(request):
    # Fetch the booking and driver
    booking_id = request.GET.get('id')
    driver_id = request.session.get('id')  # Assuming the driver's session holds the ID
    booking = CabBooking.objects.get(id=booking_id)
    driver = DriverRegister.objects.get(id=driver_id)

    if request.method == 'POST':
        try:
            # Get the distance input
            distance = request.POST.get('distance')

            # Check if the distance is a valid number
            if distance:
                distance = Decimal(distance)  # Convert distance to Decimal

                # Update booking's distance and price
                booking.distance = distance
                booking.price = distance * driver.rate_per_km  # Calculate price based on distance
                booking.status = 'completed'  # Mark as completed, if needed
                booking.save()

                # Success message and redirect
                messages.success(request, "Distance and price updated successfully.")
                return redirect('driverindex')  # Adjust as per your redirect target

            else:
                # If no distance provided, throw an error
                messages.error(request, "Please provide a valid distance.")

        except (ValueError, InvalidOperation):
            # Handle invalid number input or invalid Decimal operation
            messages.error(request, "Invalid distance value. Please enter a valid number.")

    # Render the template with the booking details
    return render(request, 'cab/update_distance.html', {'booking': booking})


def pay_ride(request):
    booking_id = request.GET.get('id')
    booking = CabBooking.objects.get(id=booking_id)
    return render(request,'user/pay_ride.html',{'booking':booking})

def pay_for_booking(request):
    booking_id = request.GET.get('id')
    if request.method == "POST":
        # Get the booking object
        booking = get_object_or_404(CabBooking, id=booking_id)

        # Update the payment field to "paid"
        booking.payment = "paid"
        booking.save()

        # Add a success message
        messages.success(request, f"Payment for booking ID {booking.id} completed successfully!")

        # Redirect to the index page
        return redirect('userindex')  # Replace 'userindex' with the correct view name
    else:
        return HttpResponse("Invalid request method.", status=405)
    

def payment_history(request):
    user_id = request.session.get('id')
    payment = CabBooking.objects.filter(user_id=user_id,status='completed',payment='paid')
    return render(request,'user/payment_history.html',{'payment':payment})


def earnings_overview(request):
    driver_id = request.session.get('id')
    today = timezone.now().date()  # Get today's date
    earning = CabBooking.objects.filter(driver_id=driver_id, payment='paid', booking_date__date=today)
    return render(request , 'cab/earnings_ovreview.html',{'earning':earning})

def room_booking_history(request):
    user_id = request.session.get('id')  # Fetch user ID from session
    room_bookings = RoomBooking.objects.filter(user_id=user_id).order_by('-booking_date')  # Fetch bookings for the user
    return render(request, 'user/room_booking_history.html', {'room_bookings': room_bookings})



from django.shortcuts import render, get_object_or_404
from django.http import HttpResponse

def view_vacated_hostelers(request, hostel_id):
    # Get the specific hostel
    hostel = get_object_or_404(Hostel, id=hostel_id)
    
    # Filter RoomBooking for vacated users in the specified hostel
    vacated_bookings = RoomBooking.objects.filter(hostel=hostel, status='Vacated')

    context = {
        'hostel': hostel,
        'vacated_bookings': vacated_bookings,
    }
    return render(request, 'hostel/view_vacated_hostelers.html', context)

def search_hostels(request):
    query = request.GET.get("q", "")
    if query:
        hostels = Hostel.objects.filter(location__icontains=query)  # Adjust filter as needed
        data = [
            {
                "id": hostel.id,
                "name": hostel.name,
                "location": hostel.location,
                "price_per_night": hostel.price_per_night,
                "image_url": hostel.image.url,
                "owner_name": hostel.owner_name,
                "room_types": hostel.room_types,
            }
            for hostel in hostels
        ]
    else:
        data = []
    
    return JsonResponse(data, safe=False)

