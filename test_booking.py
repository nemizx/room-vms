import requests
import json
from datetime import datetime, timedelta

BASE_URL = 'http://localhost:5000'
SESSION = requests.Session()

def print_response(r):
    print(f"Status: {r.status_code}")
    print(f"Response: {r.json()}")
    print("-------------------")

def test_flow():
    # 1. Sign up
    print("\nTesting Sign Up...")
    signup_data = {
        "username": "testuser",
        "password": "testpass123"
    }
    r = SESSION.post(f"{BASE_URL}/register", json=signup_data)
    print_response(r)

    # 2. Login
    print("\nTesting Login...")
    r = SESSION.post(f"{BASE_URL}/login", json=signup_data)
    print_response(r)

    # 3. Get rooms
    print("\nGetting Rooms...")
    r = SESSION.get(f"{BASE_URL}/rooms")
    print_response(r)
    rooms = r.json()
    first_room_id = rooms[0]['id']

    # 4. Book a room
    print("\nTesting First Booking...")
    tomorrow = (datetime.now() + timedelta(days=1)).strftime('%Y-%m-%d')
    booking_data = {
        "room_id": first_room_id,
        "date": tomorrow,
        "start_time": "09:00",
        "end_time": "10:00"
    }
    r = SESSION.post(f"{BASE_URL}/book", json=booking_data)
    print_response(r)

    # 5. Try to book same slot (should fail)
    print("\nTesting Double Booking (should fail)...")
    r = SESSION.post(f"{BASE_URL}/book", json=booking_data)
    print_response(r)

    # 6. View my bookings
    print("\nViewing My Bookings...")
    r = SESSION.get(f"{BASE_URL}/my-bookings")
    print_response(r)

    # 7. Check availability
    print("\nChecking Room Availability...")
    r = SESSION.get(f"{BASE_URL}/availability", 
                   params={"room_id": first_room_id, "week_start": tomorrow})
    print_response(r)

    # 8. Logout
    print("\nTesting Logout...")
    r = SESSION.post(f"{BASE_URL}/logout")
    print_response(r)

def test_visitor_management():
    print("\nTesting Visitor Management...")
    
    # Check-in visitor
    print("\nTesting Visitor Check-in...")
    visitor_data = {
        "name": "John Doe",
        "contact_person": "Jane Smith",
        "contact_number": "1234567890",
        "purpose": "Meeting with HR"
    }
    r = SESSION.post(f"{BASE_URL}/visitor/check-in", json=visitor_data)
    print_response(r)
    visitor_id = r.json()['visitor_id']
    
    # Get visitors list
    print("\nGetting Visitors List...")
    r = SESSION.get(f"{BASE_URL}/visitors")
    print_response(r)
    
    # Check-out visitor
    print("\nTesting Visitor Check-out...")
    r = SESSION.post(f"{BASE_URL}/visitor/check-out/{visitor_id}")
    print_response(r)

if __name__ == "__main__":
    try:
        test_flow()
        test_visitor_management()
    except requests.exceptions.ConnectionError:
        print("Error: Cannot connect to server. Make sure the Flask app is running!")
