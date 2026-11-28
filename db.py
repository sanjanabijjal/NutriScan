# db.py
import sqlite3
from pathlib import Path
from werkzeug.security import generate_password_hash, check_password_hash
import json

DB_PATH = Path(__file__).parent / "nutriscan.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password_hash TEXT,
        name TEXT,
        age INTEGER,
        gender TEXT,
        height_cm REAL,
        weight_kg REAL,
        health_conditions TEXT,
        allergies TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    c.execute('''
    CREATE TABLE IF NOT EXISTS scans (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        filename TEXT,
        parsed_json TEXT,
        numeric_json TEXT,
        score INTEGER,
        verdict TEXT,
        reasons TEXT,
        FOREIGN KEY(user_id) REFERENCES users(id)
    )
    ''')
    conn.commit()
    conn.close()

def get_conn():
    return sqlite3.connect(DB_PATH)

def create_user(username, password, profile=None):
    profile = profile or {}
    pwd_hash = generate_password_hash(password)
    conn = get_conn()
    c = conn.cursor()
    try:
        c.execute('INSERT INTO users (username, password_hash, name, age, gender, height_cm, weight_kg, health_conditions, allergies) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
                  (username, pwd_hash,
                   profile.get('name'),
                   profile.get('age'),
                   profile.get('gender'),
                   profile.get('height_cm'),
                   profile.get('weight_kg'),
                   json.dumps(profile.get('health_conditions', [])),
                   json.dumps(profile.get('allergies', []))
                   ))
        conn.commit()
        uid = c.lastrowid
    except Exception as e:
        conn.close()
        return None, str(e)
    conn.close()
    return get_user_by_id(uid), None

def get_user_by_username(username):
    conn = get_conn()
    c = conn.cursor()
    c.execute('SELECT id, username, password_hash, name, age, gender, height_cm, weight_kg, health_conditions, allergies FROM users WHERE username=?', (username,))
    row = c.fetchone()
    conn.close()
    if not row:
        return None
    return {
        "id": row[0],
        "username": row[1],
        "password_hash": row[2],
        "name": row[3],
        "age": row[4],
        "gender": row[5],
        "height_cm": row[6],
        "weight_kg": row[7],
        "health_conditions": json.loads(row[8]) if row[8] else [],
        "allergies": json.loads(row[9]) if row[9] else []
    }

def get_user_by_id(uid):
    conn = get_conn()
    c = conn.cursor()
    c.execute('SELECT id, username, password_hash, name, age, gender, height_cm, weight_kg, health_conditions, allergies FROM users WHERE id=?', (uid,))
    row = c.fetchone()
    conn.close()
    if not row:
        return None
    return {
        "id": row[0],
        "username": row[1],
        "password_hash": row[2],
        "name": row[3],
        "age": row[4],
        "gender": row[5],
        "height_cm": row[6],
        "weight_kg": row[7],
        "health_conditions": json.loads(row[8]) if row[8] else [],
        "allergies": json.loads(row[9]) if row[9] else []
    }

def verify_password(username, password):
    u = get_user_by_username(username)
    if not u:
        return False, None
    ok = check_password_hash(u['password_hash'], password)
    if ok:
        return True, u
    else:
        return False, None

def save_scan(user_id, filename, parsed_dict, numeric_dict, score, verdict, reasons):
    conn = get_conn()
    c = conn.cursor()
    c.execute('INSERT INTO scans (user_id, filename, parsed_json, numeric_json, score, verdict, reasons) VALUES (?, ?, ?, ?, ?, ?, ?)',
              (user_id, filename, json.dumps(parsed_dict), json.dumps(numeric_dict), score, verdict, json.dumps(reasons)))
    conn.commit()
    conn.close()

def get_scans_for_user(user_id, limit=50):
    conn = get_conn()
    c = conn.cursor()
    c.execute('SELECT id, created_at, filename, parsed_json, numeric_json, score, verdict, reasons FROM scans WHERE user_id=? ORDER BY created_at DESC LIMIT ?', (user_id, limit))
    rows = c.fetchall()
    conn.close()
    res = []
    for r in rows:
        res.append({
            "id": r[0],
            "created_at": r[1],
            "filename": r[2],
            "parsed": json.loads(r[3]),
            "numeric": json.loads(r[4]),
            "score": r[5],
            "verdict": r[6],
            "reasons": json.loads(r[7]) if r[7] else []
        })
    return res
def update_user_profile(user_id, profile):
    """
    Update profile fields in the users table.
    Assumes your 'users' table has columns:
    age, gender, height_cm, weight_kg, health_conditions, allergies, dob (optional).
    """
    conn = sqlite3.connect(DB_PATH)   # or whatever you use in other functions
    c = conn.cursor()

    age = profile.get("age")
    gender = profile.get("gender")
    height_cm = profile.get("height_cm")
    weight_kg = profile.get("weight_kg")
    health_conditions = profile.get("health_conditions", [])
    allergies = profile.get("allergies", [])
    dob = profile.get("dob")  # only if you created this column

    c.execute(
        """
        UPDATE users
        SET age = ?, gender = ?, height_cm = ?, weight_kg = ?,
            health_conditions = ?, allergies = ?, dob = ?
        WHERE id = ?
        """,
        (
            age,
            gender,
            height_cm,
            weight_kg,
            json.dumps(health_conditions),
            json.dumps(allergies),
            dob,
            user_id,
        ),
    )

    conn.commit()
    conn.close()
