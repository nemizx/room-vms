import sqlite3
from flask import Flask, request, jsonify, session
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta, time
from flask_cors import CORS

app = Flask(__name__)
app.secret_key = 'your_secret_key'
CORS(app)

DB_PATH = 'room_booking.db'

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()

    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS rooms (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            seats INTEGER NOT NULL,
            floor TEXT NOT NULL
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            room_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            start_time TEXT NOT NULL,
            end_time TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id),
            FOREIGN KEY(room_id) REFERENCES rooms(id)
        )
    ''')
 
    rooms = [
        ("Room A", 10, "1"),
        ("Room B", 8, "2"),
        ("Room C", 12, "1"),
        ("Room D", 6, "3")
    ]
    for name, seats, floor in rooms:
        c.execute('SELECT id FROM rooms WHERE name=? AND floor=?', (name, floor))
        if not c.fetchone():
            c.execute('INSERT INTO rooms (name, seats, floor) VALUES (?, ?, ?)', (name, seats, floor))
    conn.commit()
    conn.close()

init_db()


@app.route('/register', methods=['POST'])
def register():
    try:
        # Validate request data
        if not request.is_json:
            return jsonify({'error': 'Content-Type must be application/json'}), 400
        
        data = request.get_json()
        if not data:
            return jsonify({'error': 'No JSON data provided'}), 400
        
        if 'username' not in data or 'password' not in data:
            return jsonify({'error': 'Username and password required'}), 400
        
        username = data['username']
        password = data['password']
        
        # Basic validation
        if not username or not password:
            return jsonify({'error': 'Username and password cannot be empty'}), 400
        
        if len(username) < 3:
            return jsonify({'error': 'Username must be at least 3 characters'}), 400
        
        if len(password) < 6:
            return jsonify({'error': 'Password must be at least 6 characters'}), 400
        
        hashed_password = generate_password_hash(password)
        
        conn = get_db()
        try:
            conn.execute('INSERT INTO users (username, password) VALUES (?, ?)', (username, hashed_password))
            conn.commit()
            return jsonify({'message': 'User registered successfully'}), 201
        except sqlite3.IntegrityError:
            return jsonify({'error': 'Username already exists'}), 400
        finally:
            conn.close()
            
    except Exception as e:
        app.logger.error(f"Registration error: {str(e)}")
        return jsonify({'error': 'Internal server error'}), 500

@app.route('/login', methods=['POST'])
def login():
    try:
        # Validate request data
        if not request.is_json:
            return jsonify({'error': 'Content-Type must be application/json'}), 400
        
        data = request.get_json()
        if not data:
            return jsonify({'error': 'No JSON data provided'}), 400
        
        if 'username' not in data or 'password' not in data:
            return jsonify({'error': 'Username and password required'}), 400
        
        username = data['username']
        password = data['password']
        
        if not username or not password:
            return jsonify({'error': 'Username and password cannot be empty'}), 400
        
        conn = get_db()
        try:
            user = conn.execute('SELECT * FROM users WHERE username=?', (username,)).fetchone()
            if user and check_password_hash(user['password'], password):
                session['user_id'] = user['id']
                return jsonify({'message': 'Logged in successfully', 'user_id': user['id']}), 200
            else:
                return jsonify({'error': 'Invalid username or password'}), 401
        finally:
            conn.close()
            
    except Exception as e:
        app.logger.error(f"Login error: {str(e)}")
        return jsonify({'error': 'Internal server error'}), 500

def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'error': 'Authentication required'}), 401
        return f(*args, **kwargs)
    return decorated

@app.route('/rooms', methods=['GET'])
def get_rooms():
    try:
        conn = get_db()
        try:
            rooms = conn.execute('SELECT * FROM rooms').fetchall()
            return jsonify([dict(r) for r in rooms]), 200
        finally:
            conn.close()
    except Exception as e:
        app.logger.error(f"Get rooms error: {str(e)}")
        return jsonify({'error': 'Internal server error'}), 500

def get_time_slots():
    slots = []
    start = time(9, 0)
    end = time(18, 30)
    curr = datetime.combine(datetime.today(), start)
    end_dt = datetime.combine(datetime.today(), end)
    while curr <= end_dt - timedelta(minutes=30):
        slot_start = curr.time()
        slot_end = (curr + timedelta(minutes=30)).time()
        slots.append((slot_start.strftime('%H:%M'), slot_end.strftime('%H:%M')))
        curr += timedelta(minutes=30)
    return slots

@app.route('/book', methods=['POST'])
@login_required
def book_room():
    try:
        # Validate request data
        if not request.is_json:
            return jsonify({'error': 'Content-Type must be application/json'}), 400
        
        data = request.get_json()
        if not data:
            return jsonify({'error': 'No JSON data provided'}), 400
        
        required_fields = ['room_id', 'date', 'start_time', 'end_time']
        for field in required_fields:
            if field not in data:
                return jsonify({'error': f'{field} is required'}), 400
        
        user_id = session['user_id']
        room_id = data['room_id']
        date = data['date']  # 'YYYY-MM-DD'
        start_time = data['start_time']
        end_time = data['end_time']

        # Validate booking duration
        fmt = '%H:%M'
        try:
            st = datetime.strptime(start_time, fmt)
            et = datetime.strptime(end_time, fmt)
        except ValueError:
            return jsonify({'error': 'Invalid time format. Use HH:MM'}), 400
            
        if (et - st).total_seconds() > 90*60:
            return jsonify({'error': 'Maximum booking duration is 1.5 hours'}), 400

        # Validate time slots
        allowed_slots = get_time_slots()
        allowed_times = [s[0] for s in allowed_slots]
        if start_time not in allowed_times or end_time not in [s[1] for s in allowed_slots]:
            return jsonify({'error': 'Invalid time slot'}), 400

        # Validate booking date
        today = datetime.today().date()
        try:
            booking_date = datetime.strptime(date, '%Y-%m-%d').date()
        except ValueError:
            return jsonify({'error': 'Invalid date format. Use YYYY-MM-DD'}), 400
            
        if booking_date < today or booking_date > today + timedelta(days=13):
            return jsonify({'error': 'Can only book up to 2 weeks in advance'}), 400

        conn = get_db()
        try:
            # Check for overlapping bookings
            overlap = conn.execute('''
                SELECT * FROM bookings
                WHERE room_id=? AND date=? AND (
                    (start_time < ? AND end_time > ?) OR
                    (start_time < ? AND end_time > ?) OR
                    (start_time >= ? AND end_time <= ?)
                )
            ''', (room_id, date, end_time, end_time, start_time, start_time, start_time, end_time)).fetchone()
            
            if overlap:
                return jsonify({'error': 'Time slot already booked'}), 400

            # Create booking
            conn.execute('''
                INSERT INTO bookings (user_id, room_id, date, start_time, end_time)
                VALUES (?, ?, ?, ?, ?)
            ''', (user_id, room_id, date, start_time, end_time))
            conn.commit()
            return jsonify({'message': 'Room booked successfully'}), 201
        finally:
            conn.close()
            
    except Exception as e:
        app.logger.error(f"Booking error: {str(e)}")
        return jsonify({'error': 'Internal server error'}), 500

@app.route('/search-rooms', methods=['GET'])
def search_rooms():
    """Search for available rooms by date and capacity"""
    try:
        date = request.args.get('date')  # 'YYYY-MM-DD'
        min_seats = request.args.get('min_seats', type=int)
        
        if not date:
            return jsonify({'error': 'date parameter is required'}), 400
        
        if not min_seats:
            return jsonify({'error': 'min_seats parameter is required'}), 400
            
        try:
            search_date = datetime.strptime(date, '%Y-%m-%d').date()
        except ValueError:
            return jsonify({'error': 'Invalid date format. Use YYYY-MM-DD'}), 400
        
        # Validate booking date
        today = datetime.today().date()
        if search_date < today or search_date > today + timedelta(days=13):
            return jsonify({'error': 'Can only search up to 2 weeks in advance'}), 400
        
        conn = get_db()
        try:
            # Get rooms that meet capacity requirements
            rooms = conn.execute('''
                SELECT * FROM rooms 
                WHERE seats >= ? 
                ORDER BY seats, name
            ''', (min_seats,)).fetchall()
            
            if not rooms:
                return jsonify({'message': 'No rooms found with required capacity', 'rooms': []}), 200
            
            # Get availability for each room
            slots = get_time_slots()
            available_rooms = []
            
            for room in rooms:
                # Get bookings for this room on this date
                bookings = conn.execute('''
                    SELECT start_time, end_time FROM bookings
                    WHERE room_id=? AND date=?
                ''', (room['id'], date)).fetchall()
                
                booked_slots = [(b['start_time'], b['end_time']) for b in bookings]
                available_slots = []
                
                for slot in slots:
                    slot_start, slot_end = slot
                    # Check if this slot is available
                    is_available = not any(
                        not (slot_end <= b[0] or slot_start >= b[1])
                        for b in booked_slots
                    )
                    
                    if is_available:
                        available_slots.append({'start': slot_start, 'end': slot_end})
                
                room_info = dict(room)
                room_info['available_slots'] = available_slots
                room_info['total_available_slots'] = len(available_slots)
                available_rooms.append(room_info)
            
            return jsonify({
                'date': date,
                'min_seats': min_seats,
                'rooms': available_rooms
            }), 200
            
        finally:
            conn.close()
            
    except Exception as e:
        app.logger.error(f"Room search error: {str(e)}")
        return jsonify({'error': 'Internal server error'}), 500

@app.route('/availability', methods=['GET'])
def weekly_availability():
    """Get weekly availability for a specific room (legacy endpoint)"""
    try:
        room_id = request.args.get('room_id')
        week_start = request.args.get('week_start')  # 'YYYY-MM-DD'
        
        if not room_id or not week_start:
            return jsonify({'error': 'room_id and week_start parameters are required'}), 400
        
        try:
            start_date = datetime.strptime(week_start, '%Y-%m-%d').date()
        except ValueError:
            return jsonify({'error': 'Invalid date format. Use YYYY-MM-DD'}), 400
            
        slots = get_time_slots()
        week = []
        
        conn = get_db()
        try:
            for i in range(7):
                day = start_date + timedelta(days=i)
                bookings = conn.execute('''
                    SELECT start_time, end_time FROM bookings
                    WHERE room_id=? AND date=?
                ''', (room_id, day.strftime('%Y-%m-%d'))).fetchall()
                
                booked = [(b['start_time'], b['end_time']) for b in bookings]
                day_slots = []
                
                for s in slots:
                    slot_start, slot_end = s
                    overlap = any(
                        not (slot_end <= b[0] or slot_start >= b[1])
                        for b in booked
                    )
                    day_slots.append({'start': slot_start, 'end': slot_end, 'booked': overlap})
                
                week.append({'date': day.strftime('%Y-%m-%d'), 'slots': day_slots})
            
            return jsonify(week), 200
        finally:
            conn.close()
            
    except Exception as e:
        app.logger.error(f"Availability error: {str(e)}")
        return jsonify({'error': 'Internal server error'}), 500

@app.route('/logout', methods=['POST'])
def logout():
    try:
        session.pop('user_id', None)
        return jsonify({'message': 'Logged out successfully'}), 200
    except Exception as e:
        app.logger.error(f"Logout error: {str(e)}")
        return jsonify({'error': 'Internal server error'}), 500

@app.route('/my-bookings', methods=['GET'])
@login_required
def get_user_bookings():
    try:
        user_id = session['user_id']
        conn = get_db()
        try:
            bookings = conn.execute('''
                SELECT b.*, r.name as room_name 
                FROM bookings b 
                JOIN rooms r ON b.room_id = r.id 
                WHERE b.user_id = ? 
                ORDER BY date, start_time
            ''', (user_id,)).fetchall()
            return jsonify([dict(b) for b in bookings]), 200
        finally:
            conn.close()
            
    except Exception as e:
        app.logger.error(f"Get user bookings error: {str(e)}")
        return jsonify({'error': 'Internal server error'}), 500

# Health check endpoint
@app.route('/health', methods=['GET'])
def health_check():
    return jsonify({'status': 'healthy', 'timestamp': datetime.now().isoformat()}), 200

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)