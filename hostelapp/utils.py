from geopy.distance import geodesic

# def calculate_distance_and_fare(start_coords, stop_coords):
#     # Calculate distance
#     distance_km = geodesic(start_coords, stop_coords).km
#     base_fare = 10  # e.g., $10 per km
#     total_fare = base_fare * distance_km
#     return distance_km, total_fare

import os
from pathlib import Path

import requests
from dotenv import load_dotenv
from geopy.distance import geodesic

# Load variables from the .env file in the project root
load_dotenv(Path(__file__).resolve().parent.parent / '.env')

# Google Maps Geocoding API endpoint and your API key (read from .env)
API_KEY = os.getenv('GOOGLE_MAPS_API_KEY')
GEOCODE_URL = 'https://maps.googleapis.com/maps/api/geocode/json'

def get_coordinates(address):
    """
    Get the latitude and longitude for a given address using the Google Maps Geocoding API.
    """
    params = {
        'address': address,
        'key': API_KEY
    }
    
    response = requests.get(GEOCODE_URL, params=params, timeout=10)
    result = response.json()

    if result['status'] == 'OK':
        location = result['results'][0]['geometry']['location']
        lat = location['lat']
        lng = location['lng']
        return lat, lng
    else:
        raise ValueError(f"Unable to get coordinates for {address}. Error: {result['status']}")

def calculate_distance(start_address, stop_address):
    """
    Calculate the distance between the start and stop addresses.
    """
    start_lat, start_lng = get_coordinates(start_address)
    stop_lat, stop_lng = get_coordinates(stop_address)
    
    start_coords = (start_lat, start_lng)
    stop_coords = (stop_lat, stop_lng)

    # Calculate the distance between start and stop location
    distance = geodesic(start_coords, stop_coords).km  # Distance in kilometers
    return distance

# Example usage (only runs when this file is executed directly, not when the
# website starts; before, it sent a Google Maps request on every startup).
if __name__ == '__main__':
    start_address = "New York, NY"
    stop_address = "Los Angeles, CA"

    try:
        distance = calculate_distance(start_address, stop_address)
        print(f"Distance between {start_address} and {stop_address}: {distance:.2f} km")
    except Exception as e:
        print(e)
