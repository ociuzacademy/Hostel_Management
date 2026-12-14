from django.db import models
from django.contrib.contenttypes.models import ContentType
from django.contrib.contenttypes.fields import GenericForeignKey
from django.utils.timezone import now



class User_Register(models.Model):
    name=models.CharField(max_length=100)
    email=models.CharField(max_length=100)
    phone=models.CharField(max_length=100)
    password=models.CharField(max_length=100)
    place=models.CharField(max_length=100)
    status = models.CharField(max_length=20,default='approved')  # Indicates whether the user is approved by admin
    is_active = models.BooleanField(default=True)  # Indicates whether the account is active or deactivated
    utype = models.CharField(max_length=10,default='user')
    hostel_id = models.CharField(max_length=10,null=True,blank=True)
    proof = models.ImageField(upload_to='user_proof/')



class DriverRegister(models.Model):
    photo=models.ImageField(upload_to='drivers/')
    firstname=models.CharField(max_length=100)
    lastname=models.CharField(max_length=100)
    email=models.CharField(max_length=100)
    phone=models.CharField(max_length=100)
    location = models.CharField(max_length=100,default="")
    vehicle_image=models.ImageField(upload_to='vehicle_images/')
    vehicle_model=models.CharField(max_length=100)
    vehicle_number=models.CharField(max_length=100)
    license_number=models.CharField(max_length=100)
    num_passenger=models.IntegerField()
    rate_per_km=models.DecimalField(max_digits=10,decimal_places=2,default=0.00)
    regisration_date=models.DateTimeField(auto_now_add=True)
    status=models.CharField(max_length=20,default='Unavailable')
    password=models.CharField(max_length=100)
    utye = models.CharField(max_length=20,default='driver')
    is_active = models.BooleanField(default=False)
    proof = models.ImageField(upload_to='driver_proof/')

class CabBooking(models.Model):
    user = models.ForeignKey(User_Register, on_delete=models.CASCADE)
    driver = models.ForeignKey(DriverRegister, on_delete=models.CASCADE)
    pickup_location = models.CharField(max_length=225)
    destination = models.CharField(max_length=225)
    distance = models.DecimalField(decimal_places=2, max_digits=10, null=True, blank=True)  # Editable by admin/driver
    pickup_time = models.DateTimeField()
    num_passenger = models.IntegerField()
    num_days = models.IntegerField()
    booking_date = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=100, default='pending')
    payment = models.CharField(max_length=50, default='pending')
    price = models.DecimalField(decimal_places=2, max_digits=10, null=True, blank=True)

        
class Hostel(models.Model):
    cooks = models.ManyToManyField('Cook', related_name='hostels',blank=True)
    name = models.CharField(max_length=255)
    image = models.ImageField(upload_to='hostel_images/')  # Path where images will be uploaded
    location = models.CharField(max_length=255)
    room_types = models.TextField()
    num_rooms = models.IntegerField(default=1)
    facilities = models.TextField()
    price_per_night = models.DecimalField(max_digits=10, decimal_places=2)
    owner_name = models.CharField(max_length=255)
    contact_number = models.CharField(max_length=15)
    email = models.EmailField()
    description = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    password= models.CharField(max_length=100)
    utye = models.CharField(max_length=20,default='hostel')
    is_active = models.BooleanField(default=False)
    approved = models.CharField(max_length=100,default='pending')


class RoomBooking(models.Model):
    STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Accepted', 'Accepted'),
        ('Vacated', 'Vacated'),
    ]
    user = models.ForeignKey(User_Register, on_delete=models.CASCADE)
    hostel = models.ForeignKey(Hostel, on_delete=models.CASCADE)
    user_name = models.CharField(max_length=100)
    room_type=models.CharField(max_length=100)
    check_in = models.DateField()
    check_out = models.DateField()
    num_guests = models.IntegerField()
    booking_date = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=50, choices=STATUS_CHOICES, default='Pending')

class Cook(models.Model):
    hostel = models.ForeignKey(Hostel, related_name='cook', on_delete=models.CASCADE)
    name=models.CharField(max_length=100)
    contact_num=models.CharField(max_length=100)
    email=models.EmailField()
    experties=models.CharField(max_length=100)
    date_added = models.DateTimeField(auto_now_add=True)
    password= models.CharField(max_length=100)
    is_active = models.BooleanField(default=True)
    utye = models.CharField(max_length=20,default='cook')
    proof = models.ImageField(upload_to='cook_proof')

class Menu(models.Model):
    cook = models.ForeignKey(Cook, on_delete=models.CASCADE)
    hostel = models.ForeignKey(Hostel, on_delete=models.CASCADE)  # Link menu to hostel
    meal_name = models.CharField(max_length=255)
    meal_type = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=6, decimal_places=2)

class UserFeedback(models.Model):
    user= models.ForeignKey(User_Register,on_delete=models.CASCADE,null=True,blank=True)
    cook=models.ForeignKey(Cook,on_delete=models.CASCADE,null=True,blank=True)
    hostel=models.ForeignKey(Hostel,on_delete=models.CASCADE,null=True,blank=True)
    cab=models.ForeignKey(DriverRegister,on_delete=models.CASCADE,null=True,blank=True)
    rating=models.IntegerField()
    feedback=models.TextField()
    created_at=models.DateTimeField(auto_now_add=True)


class UserNotification(models.Model):
    user = models.ForeignKey(User_Register, on_delete=models.CASCADE, related_name='notifications')
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)

    def __str__(self):
        return f"Notification for {self.user.name}"
    

class HostelNotification(models.Model):
    hostel = models.ForeignKey(Hostel, on_delete=models.CASCADE, related_name='notifications')
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)

    def __str__(self):
        return f"Notification for {self.hostel.name}"
    
class DriverNotification(models.Model):
    driver = models.ForeignKey(DriverRegister, on_delete=models.CASCADE, related_name='notifications')
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)

    def __str__(self):
        return f"Notification for {self.driver.firstname}"
    
class CookNotification(models.Model):
    cook = models.ForeignKey(Cook, on_delete=models.CASCADE, related_name='notifications')
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)

    def __str__(self):
        return f"Notification for {self.cook.name}"

class Cab_Payment(models.Model):
    user = models.ForeignKey(User_Register,on_delete=models.CASCADE,related_name='userpayment')
    driver = models.ForeignKey(DriverRegister,on_delete=models.CASCADE,related_name='driverpayment')
    rate_per_km = models.DecimalField(decimal_places=2,max_digits=5)
    price = models.DecimalField(decimal_places=2,max_digits=5)

