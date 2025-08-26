from flask import Flask, request, jsonify, session
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
from datetime import datetime, timedelta

app = Flask(__name__)
# Enable CORS only for frontend origin
CORS(app, origins=["http://localhost:3000"], supports_credentials=True)
app.secret_key = 'your-secret-key'

def init_db():
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    
    # Create users table
    c.execute('''
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL
    )
    ''')

    # Create rooms table
    c.execute('''
    CREATE TABLE IF NOT EXISTS rooms (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        capacity INTEGER NOT NULL
    )
    ''')

    # Create bookings table
    c.execute('''
    CREATE TABLE IF NOT EXISTS bookings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        room_id INTEGER NOT NULL,
        user_id INTEGER NOT NULL,
        date DATE NOT NULL,
        start_time TIME NOT NULL,
        end_time TIME NOT NULL,
        FOREIGN KEY (room_id) REFERENCES rooms (id),
        FOREIGN KEY (user_id) REFERENCES users (id)
    )
    ''')

    # Create visitors table
    c.execute('''
    CREATE TABLE IF NOT EXISTS visitors (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        contact_person TEXT NOT NULL,
        contact_number TEXT NOT NULL,
        time_in TIMESTAMP NOT NULL,
        time_out TIMESTAMP,
        purpose TEXT NOT NULL,
        status TEXT DEFAULT 'checked-in'
    )
    ''')

    # Insert default room if none exists
    c.execute('SELECT COUNT(*) FROM rooms')
    if c.fetchone()[0] == 0:
        c.execute('INSERT INTO rooms (name, capacity) VALUES (?, ?)', ('Meeting Room 1', 10))
    
    conn.commit()
    conn.close()

@app.route('/visitor/check-in', methods=['POST'])
def visitor_check_in():
    data = request.get_json()
    if not all(k in data for k in ['name', 'contact_person', 'contact_number', 'purpose']):
        return jsonify({'error': 'Missing required fields'}), 400

    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    
    try:
        c.execute('''
            INSERT INTO visitors (name, contact_person, contact_number, purpose, time_in)
            VALUES (?, ?, ?, ?, ?)
        ''', (
            data['name'],
            data['contact_person'],
            data['contact_number'],
            data['purpose'],
            datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        ))
        visitor_id = c.lastrowid
        conn.commit()
        return jsonify({'message': 'Visitor checked in successfully', 'visitor_id': visitor_id})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

@app.route('/visitor/check-out/<int:visitor_id>', methods=['POST'])
def visitor_check_out(visitor_id):
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    
    try:
        c.execute('''
            UPDATE visitors 
            SET time_out = ?, status = 'checked-out' 
            WHERE id = ? AND status = 'checked-in'
        ''', (datetime.now().strftime('%Y-%m-%d %H:%M:%S'), visitor_id))
        
        if c.rowcount == 0:
            return jsonify({'error': 'Visitor not found or already checked out'}), 404
            
        conn.commit()
        return jsonify({'message': 'Visitor checked out successfully'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

@app.route('/visitors', methods=['GET'])
def get_visitors():
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    
    try:
        c.execute('SELECT * FROM visitors ORDER BY time_in DESC')
        visitors = [{
            'id': row[0],
            'name': row[1],
            'contact_person': row[2],
            'contact_number': row[3],
            'time_in': row[4],
            'time_out': row[5],
            'purpose': row[6],
            'status': row[7]
        } for row in c.fetchall()]
        return jsonify(visitors)
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

@app.errorhandler(Exception)
def handle_error(error):
    response = {"error": str(error)}
    return jsonify(response), getattr(error, 'code', 500)

# ...existing code...

if __name__ == '__main__':
    init_db()
    app.run(debug=True)