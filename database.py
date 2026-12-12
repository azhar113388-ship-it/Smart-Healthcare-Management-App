"""Database layer (SQLite). Saari SQL queries isi file mein hain."""
import sqlite3
from contextlib import contextmanager

DB_PATH = "healthcare.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS patients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    dob TEXT NOT NULL,
    gender TEXT NOT NULL,
    phone TEXT NOT NULL,
    blood_group TEXT,
    address TEXT,
    allergies TEXT
);
CREATE TABLE IF NOT EXISTS doctors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    specialization TEXT NOT NULL,
    phone TEXT,
    active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS appointments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    doctor_id INTEGER NOT NULL REFERENCES doctors(id),
    date TEXT NOT NULL,
    time TEXT NOT NULL,
    reason TEXT,
    status TEXT NOT NULL DEFAULT 'Scheduled'
);
CREATE UNIQUE INDEX IF NOT EXISTS one_booking_per_slot
    ON appointments(doctor_id, date, time) WHERE status != 'Cancelled';
CREATE TABLE IF NOT EXISTS records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    date TEXT NOT NULL,
    systolic INTEGER,
    diastolic INTEGER,
    heart_rate INTEGER,
    temperature REAL,
    sugar INTEGER,
    weight REAL,
    diagnosis TEXT,
    prescription TEXT
);
CREATE TABLE IF NOT EXISTS bills (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    date TEXT NOT NULL,
    description TEXT NOT NULL,
    amount REAL NOT NULL,
    status TEXT NOT NULL DEFAULT 'Unpaid'
);
"""

# Parent tables pehle, taake restore ke waqt foreign keys sahi rahen.
TABLES = ["patients", "doctors", "appointments", "records", "bills"]


@contextmanager
def connect():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        with conn:  # success par commit, error par rollback
            yield conn
    finally:
        conn.close()


def init_db():
    with connect() as conn:
        conn.executescript(SCHEMA)


def query(sql, params=()):
    with connect() as conn:
        return [dict(row) for row in conn.execute(sql, params).fetchall()]


def execute(sql, params=()):
    with connect() as conn:
        return conn.execute(sql, params).lastrowid


def _columns(conn, table):
    return [row["name"] for row in conn.execute(f"PRAGMA table_info({table})")]


def export_all():
    return {table: query(f"SELECT * FROM {table}") for table in TABLES}


def import_all(data):
    """Backup restore karta hai. Koi bhi error ho to purana data waisa hi rehta hai."""
    if not isinstance(data, dict) or not all(isinstance(data.get(t), list) for t in TABLES):
        raise ValueError("Yeh is app ki backup file nahi hai.")
    with connect() as conn:
        for table in reversed(TABLES):
            conn.execute(f"DELETE FROM {table}")
        for table in TABLES:
            columns = _columns(conn, table)
            sql = (f"INSERT INTO {table} ({','.join(columns)}) "
                   f"VALUES ({','.join('?' * len(columns))})")
            for row in data[table]:
                if not isinstance(row, dict) or set(row) != set(columns):
                    raise ValueError(f"'{table}' ka data kharab hai.")
                conn.execute(sql, [row[c] for c in columns])
