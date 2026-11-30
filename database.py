"""
database.py - everything that touches the SQLite database, plus the rules built on top of it
(password hashing, login lock, donor eligibility, blood-group compatibility).

This file does not import Streamlit, so it can be tested on its own.
"""
import hashlib
import hmac
import math
import os
import secrets
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

# The database file sits next to this script, wherever the app is started from
DB_PATH = Path(__file__).resolve().parent / "blood_bank.db"

def create_connection():
    return sqlite3.connect(DB_PATH)

# Creates the tables and the admin account if they are missing (safe to call on every run)
def init_db():
    create_tables()
    ensure_admin()

# ---- Settings you can change ----
BLOOD_GROUPS = ["A+","A-","B+","B-","AB+","AB-","O+","O-"]
MEDICAL_CONDITIONS = ["None","Diabetes","Hypertension (high blood pressure)","Heart disease","Anemia","Asthma","Hepatitis / HIV","Cancer","Epilepsy","Other"]
BLOCKING_CONDITIONS = {"Heart disease","Hepatitis / HIV","Cancer","Epilepsy","Anemia"}   # screened as "not eligible"
DONATION_GAP_DAYS = 90        # minimum gap between two donations
MAX_LOGIN_ATTEMPTS = 5        # wrong passwords allowed before a lock
LOCK_MINUTES = 5              # how long the lock lasts
ADMIN_EMAIL = "admin@bloodportal.com"

# Who can donate to whom: recipient group -> donor groups that are compatible
COMPATIBLE_DONORS = {
    "A+": ["A+","A-","O+","O-"], "A-": ["A-","O-"],
    "B+": ["B+","B-","O+","O-"], "B-": ["B-","O-"],
    "AB+": ["A+","A-","B+","B-","AB+","AB-","O+","O-"], "AB-": ["A-","B-","AB-","O-"],
    "O+": ["O+","O-"], "O-": ["O-"],
}

# ---- Creates the tables if they don't exist ----
def create_tables():
    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT, email TEXT UNIQUE, phone TEXT, password TEXT,
        user_type TEXT, city TEXT,
        role TEXT DEFAULT 'Both', blood_group TEXT, age INTEGER)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS donors (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER REFERENCES users(id),
        age INTEGER, blood_group TEXT)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS requests (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER REFERENCES users(id),
        blood_group_request TEXT, age_request INTEGER,
        location TEXT, phone_request TEXT,
        is_emergency INTEGER DEFAULT 0,
        required_by TEXT,
        status TEXT DEFAULT 'Active')''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS medical_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER UNIQUE REFERENCES users(id),
        conditions TEXT, other_details TEXT,
        medications TEXT, allergies TEXT, recent_procedure TEXT)''')
    # NEW: every donation a donor records (used for the 3-month eligibility rule)
    cursor.execute('''CREATE TABLE IF NOT EXISTS donation_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER REFERENCES users(id),
        donated_on TEXT)''')
    # NEW: donors who clicked "I Can Donate" on a request
    cursor.execute('''CREATE TABLE IF NOT EXISTS responses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        request_id INTEGER REFERENCES requests(id),
        donor_user_id INTEGER REFERENCES users(id),
        responded_on TEXT,
        UNIQUE(request_id, donor_user_id))''')
    # NEW: failed login tracking
    cursor.execute('''CREATE TABLE IF NOT EXISTS login_attempts (
        email TEXT PRIMARY KEY, fails INTEGER, locked_until TEXT)''')
    conn.commit()
    conn.close()

# ---- Auto-cancels requests whose required-by date has passed (runs on every page load) ----
def expire_old_requests():
    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute('''UPDATE requests SET status = 'Cancelled'
                      WHERE status = 'Active'
                      AND required_by IS NOT NULL AND required_by < ?''', (date.today().isoformat(),))
    conn.commit()
    conn.close()

# ---- password security: salted + slow hashing (PBKDF2, built into Python) ----
def hash_password(password):
    salt = secrets.token_hex(16)
    iterations = 200000
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), iterations).hex()
    return f"pbkdf2${iterations}${salt}${digest}"

def verify_password(stored, password):
    _, iterations, salt, digest = (stored or "").split("$")
    new = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(iterations)).hex()
    return hmac.compare_digest(new, digest)

# ---- creates the admin account the first time the app runs ----
def ensure_admin():
    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute('''SELECT 1 FROM users WHERE role = 'Admin' ''')
    if cursor.fetchone() is None:
        try:
            cursor.execute('''INSERT INTO users (name,email,phone,password,user_type,city,role)
                              VALUES (?,?,?,?,?,?,?)''',
                           ("Administrator", ADMIN_EMAIL, "N/A", hash_password(os.environ.get("ADMIN_PASSWORD", "Admin@123")), "Admin", "N/A", "Admin"))
            conn.commit()
        except sqlite3.IntegrityError:
            pass
    conn.close()

# ---- accounts ----
def register_user(name, email, phone, password, user_type, city, role, blood_group, age):
    conn = create_connection()
    cursor = conn.cursor()
    try:
        cursor.execute('''
            INSERT INTO users (name, email, phone, password, user_type, city, role, blood_group, age)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (name, email, phone, hash_password(password), user_type, city, role, blood_group, age))
        conn.commit()
        conn.close()
        return True
    except sqlite3.IntegrityError:
        conn.close()
        return False

def login_user(email, password):
    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute('''SELECT id, name, email, phone, user_type, city, role, blood_group, age, password
                      FROM users WHERE email = ?''', (email,))
    row = cursor.fetchone()
    if row and verify_password(row[9], password):
        conn.close()
        return row[:9]
    conn.close()
    return None

# ---- limit failed login attempts ----
def get_lock_minutes(email):
    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute('''SELECT locked_until FROM login_attempts WHERE email = ?''', (email,))
    row = cursor.fetchone()
    conn.close()
    if row and row[0]:
        until = datetime.fromisoformat(row[0])
        if until > datetime.now():
            return max(1, math.ceil((until - datetime.now()).total_seconds() / 60))
    return 0

def record_failed_attempt(email):
    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute('''SELECT fails FROM login_attempts WHERE email = ?''', (email,))
    row = cursor.fetchone()
    fails = (row[0] if row else 0) + 1
    locked_until = None
    if fails >= MAX_LOGIN_ATTEMPTS:
        locked_until = (datetime.now() + timedelta(minutes=LOCK_MINUTES)).isoformat()
        fails = 0
    cursor.execute('''INSERT OR REPLACE INTO login_attempts (email, fails, locked_until) VALUES (?,?,?)''', (email, fails, locked_until))
    conn.commit()
    conn.close()

def clear_failed_attempts(email):
    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute('''DELETE FROM login_attempts WHERE email = ?''', (email,))
    conn.commit()
    conn.close()

# ---- profile, password and account deletion ----
def update_profile(user_id, name, phone, city):
    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute('''UPDATE users SET name = ?, phone = ?, city = ? WHERE id = ?''', (name, phone, city, user_id))
    conn.commit()
    conn.close()

def update_donor_details(user_id, blood_group, age):
    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute('''UPDATE users SET blood_group = ?, age = ? WHERE id = ?''', (blood_group, age, user_id))
    cursor.execute('''UPDATE donors SET blood_group = ?, age = ? WHERE user_id = ?''', (blood_group, age, user_id))
    conn.commit()
    conn.close()

def change_password(user_id, current_password, new_password):
    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute('''SELECT password FROM users WHERE id = ?''', (user_id,))
    row = cursor.fetchone()
    if not row or not verify_password(row[0], current_password):
        conn.close()
        return False
    cursor.execute('''UPDATE users SET password = ? WHERE id = ?''', (hash_password(new_password), user_id))
    conn.commit()
    conn.close()
    return True

def check_password_for_user(user_id, password):
    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute('''SELECT password FROM users WHERE id = ?''', (user_id,))
    row = cursor.fetchone()
    conn.close()
    return bool(row) and verify_password(row[0], password)

# Removes the user and everything linked to them. The admin account cannot be deleted.
def delete_account(user_id):
    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute('''SELECT email, role FROM users WHERE id = ?''', (user_id,))
    row = cursor.fetchone()
    if not row or row[1] == 'Admin':
        conn.close()
        return False
    cursor.execute('''DELETE FROM responses WHERE donor_user_id = ?
                      OR request_id IN (SELECT id FROM requests WHERE user_id = ?)''', (user_id, user_id))
    cursor.execute('''DELETE FROM requests WHERE user_id = ?''', (user_id,))
    cursor.execute('''DELETE FROM donors WHERE user_id = ?''', (user_id,))
    cursor.execute('''DELETE FROM donation_history WHERE user_id = ?''', (user_id,))
    cursor.execute('''DELETE FROM medical_history WHERE user_id = ?''', (user_id,))
    cursor.execute('''DELETE FROM login_attempts WHERE email = ?''', (row[0],))
    cursor.execute('''DELETE FROM users WHERE id = ?''', (user_id,))
    conn.commit()
    conn.close()
    return True

# ---- medical history ----
def get_medical_history(user_id):
    conn=create_connection()
    cursor=conn.cursor()
    cursor.execute('''SELECT conditions,other_details,medications,allergies,recent_procedure FROM medical_history WHERE user_id = ?''',(user_id,))
    row=cursor.fetchone()
    conn.close()
    return row

def has_medical_history(user_id):
    return get_medical_history(user_id) is not None

# Inserts the first time, updates afterwards
def save_medical_history(user_id, conditions, other_details, medications, allergies, recent_procedure):
    conn=create_connection()
    cursor=conn.cursor()
    cursor.execute('''INSERT INTO medical_history (user_id,conditions,other_details,medications,allergies,recent_procedure)
                      VALUES (?,?,?,?,?,?)
                      ON CONFLICT(user_id) DO UPDATE SET
                        conditions=excluded.conditions, other_details=excluded.other_details,
                        medications=excluded.medications, allergies=excluded.allergies,
                        recent_procedure=excluded.recent_procedure''',
                   (user_id,", ".join(conditions),other_details,medications,allergies,recent_procedure))
    conn.commit()
    conn.close()

# ---- donors, donations and eligibility ----
def donor_registration(user_id, age, blood_group):
    conn=create_connection()
    cursor=conn.cursor()
    try:
        cursor.execute('''INSERT INTO donors (user_id,age,blood_group) VALUES (?,?,?)''',(user_id,age,blood_group))
        conn.commit()
        conn.close()
        return True
    except sqlite3.IntegrityError:
        conn.close()
        return False

def is_already_donor(user_id):
    conn=create_connection()
    cursor=conn.cursor()
    cursor.execute('''SELECT 1 FROM donors WHERE user_id = ?''',(user_id,))
    found=cursor.fetchone() is not None
    conn.close()
    return found

def cancel_donor(user_id):
    conn=create_connection()
    cursor=conn.cursor()
    cursor.execute('''DELETE FROM donors WHERE user_id = ?''',(user_id,))
    conn.commit()
    conn.close()

def record_donation(user_id, donated_on):
    conn=create_connection()
    cursor=conn.cursor()
    cursor.execute('''INSERT INTO donation_history (user_id,donated_on) VALUES (?,?)''',(user_id,donated_on.isoformat()))
    conn.commit()
    conn.close()

def last_donation(user_id):
    conn=create_connection()
    cursor=conn.cursor()
    cursor.execute('''SELECT MAX(donated_on) FROM donation_history WHERE user_id = ?''',(user_id,))
    row=cursor.fetchone()
    conn.close()
    return row[0] if row else None

# Basic screening only (the final decision belongs to a doctor / blood bank).
# Returns (list of reasons, next eligible date or None, True if a medical reason applies)
def check_eligibility(conditions, recent_procedure, last_donated):
    reasons = []
    medical = False
    cond_list = [c.strip() for c in (conditions or "").split(",")]
    if any(c in BLOCKING_CONDITIONS for c in cond_list):
        reasons.append("a condition in your medical history")
        medical = True
    if recent_procedure == "Yes":
        reasons.append("a recent surgery, transfusion, tattoo or piercing")
        medical = True
    next_date = None
    if last_donated:
        nd = date.fromisoformat(last_donated) + timedelta(days=DONATION_GAP_DAYS)
        if nd > date.today():
            next_date = nd
            reasons.append(f"a recent donation (next eligible on {nd.isoformat()})")
    return reasons, next_date, medical

def get_my_eligibility(user_id):
    mh = get_medical_history(user_id)
    return check_eligibility(mh[0] if mh else "", mh[4] if mh else "No", last_donation(user_id))

def get_my_blood_group(user_id):
    conn=create_connection()
    cursor=conn.cursor()
    cursor.execute('''SELECT COALESCE(d.blood_group, u.blood_group) FROM users u
                      LEFT JOIN donors d ON d.user_id = u.id WHERE u.id = ?''',(user_id,))
    row=cursor.fetchone()
    conn.close()
    return row[0] if row else None

# One query for the whole donor list; eligibility is worked out for each donor
def get_donor_rows():
    conn=create_connection()
    cursor=conn.cursor()
    cursor.execute('''
        SELECT u.id, u.name, u.email, u.phone, u.city, d.age, d.blood_group,
               mh.conditions, mh.recent_procedure,
               (SELECT MAX(h.donated_on) FROM donation_history h WHERE h.user_id = u.id)
        FROM donors d
        JOIN users u ON u.id = d.user_id
        LEFT JOIN medical_history mh ON mh.user_id = u.id
    ''')
    rows=cursor.fetchall()
    conn.close()
    donors=[]
    for r in rows:
        reasons, next_date, medical = check_eligibility(r[7], r[8], r[9])
        donors.append({"id":r[0],"name":r[1],"email":r[2],"phone":r[3],"city":r[4] or "","age":r[5],
                       "blood_group":r[6],"eligible":not reasons,"next_date":next_date,"medical":medical})
    donors.sort(key=lambda d: (not d["eligible"], d["name"] or ""))
    return donors

# ---- blood requests ----
def request_donor(user_id, blood_group, age, location, phone, is_emergency, required_by):
    conn=create_connection()
    cursor=conn.cursor()
    try:
        cursor.execute('''INSERT INTO requests (user_id,blood_group_request,age_request,location,phone_request,is_emergency,required_by,status) VALUES (?,?,?,?,?,?,?,'Active')''',(user_id,blood_group,age,location,phone,1 if is_emergency else 0,required_by.isoformat()))
        conn.commit()
        conn.close()
        return True
    except sqlite3.IntegrityError:
        conn.close()
        return False

def get_active_requests():
    conn=create_connection()
    cursor=conn.cursor()
    cursor.execute('''SELECT id,user_id,blood_group_request,age_request,location,phone_request,is_emergency,required_by
                      FROM requests
                      WHERE status = 'Active'
                      ORDER BY is_emergency DESC, (required_by IS NULL), required_by ASC, id DESC''')
    rows=cursor.fetchall()
    conn.close()
    return rows

def get_cancelled_requests(user_id):
    conn=create_connection()
    cursor=conn.cursor()
    cursor.execute('''SELECT id,blood_group_request,location,required_by
                      FROM requests WHERE status = 'Cancelled' AND user_id = ? ORDER BY id DESC''',(user_id,))
    rows=cursor.fetchall()
    conn.close()
    return rows

def update_request_date(request_id, user_id, new_date):
    conn=create_connection()
    cursor=conn.cursor()
    cursor.execute('''UPDATE requests SET required_by = ?, status = 'Active' WHERE id = ? AND user_id = ?''',(new_date.isoformat(),request_id,user_id))
    conn.commit()
    conn.close()

# Deletes the request and the donor responses attached to it. Only the owner can do this.
def delete_request(request_id, user_id):
    conn=create_connection()
    cursor=conn.cursor()
    cursor.execute('''SELECT 1 FROM requests WHERE id = ? AND user_id = ?''',(request_id,user_id))
    if cursor.fetchone():
        cursor.execute('''DELETE FROM responses WHERE request_id = ?''',(request_id,))
        cursor.execute('''DELETE FROM requests WHERE id = ?''',(request_id,))
        conn.commit()
    conn.close()

# ---- "I Can Donate" responses ----
def add_response(request_id, donor_user_id):
    conn=create_connection()
    cursor=conn.cursor()
    try:
        cursor.execute('''INSERT INTO responses (request_id,donor_user_id,responded_on) VALUES (?,?,?)''',(request_id,donor_user_id,date.today().isoformat()))
        conn.commit()
        conn.close()
        return True
    except sqlite3.IntegrityError:
        conn.close()
        return False

def get_my_response_ids(user_id):
    conn=create_connection()
    cursor=conn.cursor()
    cursor.execute('''SELECT request_id FROM responses WHERE donor_user_id = ?''',(user_id,))
    ids={row[0] for row in cursor.fetchall()}
    conn.close()
    return ids

def get_responses(request_id):
    conn=create_connection()
    cursor=conn.cursor()
    cursor.execute('''SELECT u.name,u.email,u.phone,u.city,COALESCE(d.blood_group,u.blood_group),r.responded_on
                      FROM responses r
                      JOIN users u ON u.id = r.donor_user_id
                      LEFT JOIN donors d ON d.user_id = u.id
                      WHERE r.request_id = ? ORDER BY r.id''',(request_id,))
    rows=cursor.fetchall()
    conn.close()
    return rows

# ---- dashboard and admin ----
def get_stats():
    conn=create_connection()
    cursor=conn.cursor()
    def one(sql):
        cursor.execute(sql)
        return cursor.fetchone()[0]
    stats={
        "users": one("SELECT COUNT(*) FROM users WHERE role != 'Admin'"),
        "donors": one("SELECT COUNT(*) FROM donors"),
        "active": one("SELECT COUNT(*) FROM requests WHERE status = 'Active'"),
        "emergency": one("SELECT COUNT(*) FROM requests WHERE status = 'Active' AND is_emergency = 1"),
        "all_requests": one("SELECT COUNT(*) FROM requests"),
        "responses": one("SELECT COUNT(*) FROM responses"),
    }
    cursor.execute("SELECT blood_group, COUNT(*) FROM donors GROUP BY blood_group")
    stats["donors_by_group"]=dict(cursor.fetchall())
    cursor.execute("SELECT blood_group_request, COUNT(*) FROM requests WHERE status = 'Active' GROUP BY blood_group_request")
    stats["requests_by_group"]=dict(cursor.fetchall())
    conn.close()
    return stats

def get_all_users():
    conn=create_connection()
    cursor=conn.cursor()
    cursor.execute('''SELECT id,name,email,phone,city,user_type,role FROM users WHERE role != 'Admin' ORDER BY id DESC''')
    rows=cursor.fetchall()
    conn.close()
    return rows

def get_all_requests():
    conn=create_connection()
    cursor=conn.cursor()
    cursor.execute('''SELECT r.id,u.name,r.blood_group_request,r.location,r.phone_request,r.is_emergency,r.required_by,r.status
                      FROM requests r LEFT JOIN users u ON u.id = r.user_id ORDER BY r.id DESC''')
    rows=cursor.fetchall()
    conn.close()
    return rows

def admin_delete_request(request_id):
    conn=create_connection()
    cursor=conn.cursor()
    cursor.execute('''DELETE FROM responses WHERE request_id = ?''',(request_id,))
    cursor.execute('''DELETE FROM requests WHERE id = ?''',(request_id,))
    conn.commit()
    conn.close()
