import requests
import json
from datetime import datetime, timedelta
import sys
import getpass

class RoomBookingCLI:
    def __init__(self):
        self.BASE_URL = 'http://localhost:5000'
        self.session = requests.Session()
        self.logged_in = False

    def print_response(self, response):
        try:
            if response.status_code in [200, 201]:
                msg = response.json().get('message', None)
                if msg:
                    print("Success:", msg)
                else:
                    return response.json()
            else:
                error_msg = response.json().get('error', 'Unknown error occurred')
                print("Error:", error_msg)
        except ValueError:
            # Handle cases where response is not valid JSON
            print(f"Error: Server returned status {response.status_code} with non-JSON response")
            print(f"Response content: {response.text}")
        except Exception as e:
            print(f"Error processing response: {str(e)}")

    def register(self):
        print("\n=== User Registration ===")
        print("(Note: Password input will be hidden for security)")
        
        username = input("Enter username: ").strip()
        if not username:
            print("Error: Username cannot be empty")
            return
        
        print("Enter your password (typing will be hidden):", end=" ", flush=True)
        password = input().strip()  # Using regular input instead of getpass
        if not password:
            print("Error: Password cannot be empty")
            return
        
        print("\nProcessing registration...")    
        try:
            response = self.session.post(
                f"{self.BASE_URL}/register",
                json={"username": username, "password": password},
                headers={'Content-Type': 'application/json'}
            )
            
            # Check for successful registration (status code 201 or 200)
            if response.status_code in [200, 201]:
                result = response.json()
                print("Registration successful! You can now login.")
                if 'message' in result:
                    print("Message:", result['message'])
            else:
                try:
                    error_data = response.json()
                    print(f"Registration failed: {error_data.get('error', 'Unknown error')}")
                except ValueError:
                    print(f"Registration failed with status {response.status_code}")
                    print(f"Response: {response.text}")
                    
        except requests.exceptions.ConnectionError:
            print("Error: Cannot connect to server. Make sure the Flask app is running!")
        except Exception as e:
            print(f"An unexpected error occurred during registration: {str(e)}")

    def login(self):
        if self.logged_in:
            print("You are already logged in!")
            return

        print("\n=== Login ===")
        username = input("Enter username: ").strip()
        if not username:
            print("Error: Username cannot be empty")
            return
            
        password = getpass.getpass("Enter password: ").strip()
        if not password:
            print("Error: Password cannot be empty")
            return
        
        try:
            response = self.session.post(
                f"{self.BASE_URL}/login",
                json={"username": username, "password": password},
                headers={'Content-Type': 'application/json'}
            )
            
            if response.status_code == 200:
                self.logged_in = True
                result = response.json()
                print("Successfully logged in!")
                if 'message' in result:
                    print("Message:", result['message'])
            else:
                try:
                    error_data = response.json()
                    print(f"Login failed: {error_data.get('error', 'Invalid credentials')}")
                except ValueError:
                    print(f"Login failed with status {response.status_code}")
                    print(f"Response: {response.text}")
                    
        except requests.exceptions.ConnectionError:
            print("Error: Cannot connect to server. Make sure the Flask app is running!")
        except Exception as e:
            print(f"An error occurred during login: {str(e)}")

    def logout(self):
        if not self.logged_in:
            print("You are not logged in!")
            return

        try:
            response = self.session.post(
                f"{self.BASE_URL}/logout",
                headers={'Content-Type': 'application/json'}
            )
            if response.status_code == 200:
                self.logged_in = False
            self.print_response(response)
        except requests.exceptions.ConnectionError:
            print("Error: Cannot connect to server. Make sure the Flask app is running!")
        except Exception as e:
            print(f"An error occurred during logout: {str(e)}")

    def list_rooms(self):
        try:
            response = self.session.get(f"{self.BASE_URL}/rooms")
            if response.status_code == 200:
                rooms = response.json()
                print("\n=== Available Rooms ===")
                print("ID | Name | Seats | Floor")
                print("-" * 30)
                for room in rooms:
                    print(f"{room['id']} | {room['name']} | {room['seats']} | {room['floor']}")
            else:
                self.print_response(response)
        except requests.exceptions.ConnectionError:
            print("Error: Cannot connect to server. Make sure the Flask app is running!")
        except Exception as e:
            print(f"An error occurred while listing rooms: {str(e)}")

    def search_rooms(self):
        """Search for rooms by date and capacity, then show availability"""
        print("\n=== Search Rooms ===")
        
        try:
            date_str = input("Enter date (YYYY-MM-DD): ").strip()
            if not date_str:
                print("Error: Date cannot be empty")
                return
                
            people_count = input("Enter number of people: ").strip()
            if not people_count:
                print("Error: Number of people cannot be empty")
                return
            
            try:
                min_seats = int(people_count)
                if min_seats <= 0:
                    print("Error: Number of people must be greater than 0")
                    return
            except ValueError:
                print("Error: Number of people must be a valid number")
                return

            response = self.session.get(
                f"{self.BASE_URL}/search-rooms",
                params={"date": date_str, "min_seats": min_seats}
            )
            
            if response.status_code == 200:
                result = response.json()
                rooms = result.get('rooms', [])
                
                if not rooms:
                    print(f"\nNo rooms available for {min_seats} people on {date_str}")
                    return
                
                print(f"\n=== Available Rooms for {min_seats} people on {date_str} ===")
                print("-" * 60)
                
                for i, room in enumerate(rooms, 1):
                    available_slots = room.get('available_slots', [])
                    print(f"\n{i}. {room['name']} (Floor {room['floor']}) - {room['seats']} seats")
                    
                    if available_slots:
                        print(f"   Available slots ({len(available_slots)} total):")
                        # Show slots in groups of 4 per line
                        for j in range(0, len(available_slots), 4):
                            slot_group = available_slots[j:j+4]
                            slot_strs = [f"{slot['start']}-{slot['end']}" for slot in slot_group]
                            print(f"   {' | '.join(slot_strs)}")
                    else:
                        print("   No available slots")
                
                # Ask if user wants to book
                book_choice = input("\nWould you like to book a room? (y/n): ").strip().lower()
                if book_choice == 'y':
                    self.book_from_search(rooms, date_str)
                    
            else:
                try:
                    error_data = response.json()
                    print(f"Search failed: {error_data.get('error', 'Unknown error')}")
                except ValueError:
                    print(f"Search failed with status {response.status_code}")
                    
        except requests.exceptions.ConnectionError:
            print("Error: Cannot connect to server. Make sure the Flask app is running!")
        except Exception as e:
            print(f"An error occurred during search: {str(e)}")

    def book_from_search(self, rooms, date_str):
        """Book a room from search results"""
        try:
            # Show available rooms again with numbers
            print("\n=== Select Room to Book ===")
            available_rooms = []
            
            for i, room in enumerate(rooms, 1):
                if room.get('available_slots'):
                    available_rooms.append(room)
                    print(f"{len(available_rooms)}. {room['name']} (Floor {room['floor']}) - {room['seats']} seats")
            
            if not available_rooms:
                print("No rooms have available slots.")
                return
            
            # Get room selection
            room_choice = input(f"\nSelect room (1-{len(available_rooms)}): ").strip()
            try:
                room_index = int(room_choice) - 1
                if room_index < 0 or room_index >= len(available_rooms):
                    print("Invalid room selection.")
                    return
            except ValueError:
                print("Invalid room selection.")
                return
            
            selected_room = available_rooms[room_index]
            available_slots = selected_room['available_slots']
            
            # Show available slots for selected room
            print(f"\n=== Available Slots for {selected_room['name']} ===")
            for i, slot in enumerate(available_slots, 1):
                print(f"{i}. {slot['start']} - {slot['end']}")
            
            # Get slot selection
            slot_choice = input(f"\nSelect time slot (1-{len(available_slots)}): ").strip()
            try:
                slot_index = int(slot_choice) - 1
                if slot_index < 0 or slot_index >= len(available_slots):
                    print("Invalid slot selection.")
                    return
            except ValueError:
                print("Invalid slot selection.")
                return
            
            selected_slot = available_slots[slot_index]
            
            # Confirm booking
            print(f"\n=== Confirm Booking ===")
            print(f"Room: {selected_room['name']} (Floor {selected_room['floor']})")
            print(f"Date: {date_str}")
            print(f"Time: {selected_slot['start']} - {selected_slot['end']}")
            
            confirm = input("\nConfirm booking? (y/n): ").strip().lower()
            if confirm != 'y':
                print("Booking cancelled.")
                return
            
            # Make the booking
            booking_data = {
                "room_id": selected_room['id'],
                "date": date_str,
                "start_time": selected_slot['start'],
                "end_time": selected_slot['end']
            }

            response = self.session.post(
                f"{self.BASE_URL}/book",
                json=booking_data,
                headers={'Content-Type': 'application/json'}
            )
            
            if response.status_code in [200, 201]:
                result = response.json()
                print("\n✓ Booking successful!")
                print(f"You have booked {selected_room['name']} on {date_str} from {selected_slot['start']} to {selected_slot['end']}")
                if 'message' in result:
                    print("Message:", result['message'])
            else:
                try:
                    error_data = response.json()
                    print(f"Booking failed: {error_data.get('error', 'Unknown error')}")
                except ValueError:
                    print(f"Booking failed with status {response.status_code}")
                    print(f"Response: {response.text}")
                    
        except Exception as e:
            print(f"An error occurred during booking: {str(e)}")

    def book_room(self):
        """Legacy booking method - redirects to new search-based flow"""
        if not self.logged_in:
            print("Please login first!")
            return
        
        print("Redirecting to room search...")
        self.search_rooms()

    def view_bookings(self):
        if not self.logged_in:
            print("Please login first!")
            return

        try:
            response = self.session.get(f"{self.BASE_URL}/my-bookings")
            if response.status_code == 200:
                bookings = response.json()
                if not bookings:
                    print("\nNo bookings found.")
                    return

                print("\n=== Your Bookings ===")
                print("Room | Date | Start Time | End Time")
                print("-" * 40)
                for booking in bookings:
                    print(f"{booking['room_name']} | {booking['date']} | {booking['start_time']} | {booking['end_time']}")
            else:
                self.print_response(response)
        except requests.exceptions.ConnectionError:
            print("Error: Cannot connect to server. Make sure the Flask app is running!")
        except Exception as e:
            print(f"An error occurred while viewing bookings: {str(e)}")

    def check_availability(self):
        try:
            room_id = input("\nEnter room ID: ").strip()
            date_str = input("Enter start date (YYYY-MM-DD): ").strip()

            response = self.session.get(
                f"{self.BASE_URL}/availability",
                params={"room_id": room_id, "week_start": date_str}
            )
            
            if response.status_code == 200:
                availability = response.json()
                print("\n=== Room Availability ===")
                for day in availability:
                    print(f"\nDate: {day['date']}")
                    print("Time Slot | Status")
                    print("-" * 25)
                    for slot in day['slots']:
                        status = "Booked" if slot['booked'] else "Available"
                        print(f"{slot['start']}-{slot['end']} | {status}")
            else:
                self.print_response(response)
        except requests.exceptions.ConnectionError:
            print("Error: Cannot connect to server. Make sure the Flask app is running!")
        except Exception as e:
            print(f"An error occurred while checking availability: {str(e)}")

    def test_connection(self):
        """Test if the server is running and accessible"""
        try:
            response = self.session.get(f"{self.BASE_URL}/health")
            if response.status_code == 200:
                print("✓ Server connection successful!")
                return True
            else:
                print(f"⚠ Server responded with status {response.status_code}")
                return False
        except requests.exceptions.ConnectionError:
            print("✗ Cannot connect to server. Make sure the Flask app is running on http://localhost:5000")
            return False
        except Exception as e:
            print(f"✗ Connection test failed: {str(e)}")
            return False

    def show_menu(self):
        print("\n=== Room Booking System ===")
        print("1. Register")
        print("2. Login")
        print("3. List Rooms")
        print("4. Book Room")
        print("5. View My Bookings")
        print("6. Check Room Availability")
        print("7. Logout")
        print("8. Test Connection")
        print("9. Exit")
        print("========================")

    def run(self):
        print("Welcome to Room Booking System!")
        
        # Test connection on startup
        print("\nTesting server connection...")
        if not self.test_connection():
            print("\nWARNING: Server connection failed. Some features may not work.")
        
        while True:
            self.show_menu()
            choice = input("\nEnter your choice (1-9): ").strip()

            try:
                if choice == '1':
                    self.register()
                elif choice == '2':
                    self.login()
                elif choice == '3':
                    self.list_rooms()
                elif choice == '4':
                    self.book_room()
                elif choice == '5':
                    self.view_bookings()
                elif choice == '6':
                    self.check_availability()
                elif choice == '7':
                    self.logout()
                elif choice == '8':
                    self.test_connection()
                elif choice == '9':
                    print("Goodbye!")
                    break
                else:
                    print("Invalid choice. Please try again.")
            except Exception as e:
                print(f"An error occurred: {str(e)}")
                print("Please try again.")

if __name__ == "__main__":
    try:
        cli = RoomBookingCLI()
        cli.run()
    except KeyboardInterrupt:
        print("\nProgram terminated by user.")
    except Exception as e:
        print(f"Fatal error: {str(e)}")
        sys.exit(1)