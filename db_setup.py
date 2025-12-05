# db_setup.py
"""
Run this once to create the database schema and seed 15 clients + 5 support accounts.
Adjust DB_CONFIG to match your MySQL server credentials.
"""

import mysql.connector
from mysql.connector import errorcode
import hashlib
import os
from datetime import datetime

# ---------- CONFIG ----------
DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "Liana0909@",
    "database": "support_system"
}
# ----------------------------

def hash_password(password: str, salt: bytes = None):
    if salt is None:
        salt = os.urandom(16)
    h = hashlib.sha256(salt + password.encode('utf-8')).hexdigest()
    return h, salt.hex()

def connect_root():
    return mysql.connector.connect(
        host=DB_CONFIG["host"],
        user=DB_CONFIG["user"],
        password=DB_CONFIG["password"],
    )

def create_db_and_tables():
    # Connect to server
    cnx = connect_root()
    cursor = cnx.cursor()
    try:
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS {DB_CONFIG['database']} DEFAULT CHARACTER SET 'utf8mb4'")
    except mysql.connector.Error as err:
        print("Failed creating database: {}".format(err))
        exit(1)

    cnx.database = DB_CONFIG['database']

    TABLES = {}
    TABLES['users'] = (
        "CREATE TABLE IF NOT EXISTS users ("
        "  id INT AUTO_INCREMENT PRIMARY KEY,"
        "  name VARCHAR(100) NOT NULL,"
        "  email VARCHAR(255) NOT NULL UNIQUE,"
        "  phone VARCHAR(30) NOT NULL,"
        "  role ENUM('client','support') NOT NULL,"
        "  password_hash VARCHAR(256) NOT NULL,"
        "  salt VARCHAR(64) NOT NULL,"
        "  created_at DATETIME NOT NULL"
        ") ENGINE=InnoDB"
    )

    TABLES['queries'] = (
        "CREATE TABLE IF NOT EXISTS queries ("
        "  query_id INT AUTO_INCREMENT PRIMARY KEY,"
        "  user_id INT NOT NULL,"
        "  mail_id VARCHAR(255) NOT NULL,"
        "  mobile_number VARCHAR(30) NOT NULL,"
        "  query_heading VARCHAR(80) NOT NULL,"
        "  query_description VARCHAR(800) NOT NULL,"
        "  status ENUM('Open','Closed') NOT NULL DEFAULT 'Open',"
        "  query_created_time DATETIME NOT NULL,"
        "  query_closed_time DATETIME NULL,"
        "  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE"
        ") ENGINE=InnoDB"
    )

    for name, ddl in TABLES.items():
        try:
            print(f"Creating table {name}...", end="")
            cursor.execute(ddl)
            print("OK")
        except mysql.connector.Error as err:
            print(err.msg)

    cnx.commit()
    cursor.close()
    cnx.close()

def seed_users():
    cnx = mysql.connector.connect(**DB_CONFIG)
    cursor = cnx.cursor()

    # Helper to insert user
    add_user = ("INSERT INTO users "
                "(name, email, phone, role, password_hash, salt, created_at) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s)")

    # Create 15 clients
    clients = []
    for i in range(1, 16):
        name = f"Client {i}"
        email = f"client{i}@example.com"
        phone = f"+1-555-000{100 + i}"  # sample
        password = "Password123!"  # same initial password for seeded accounts
        h, salt = hash_password(password)
        clients.append((name, email, phone, 'client', h, salt, datetime.utcnow()))

    # Create 5 support accounts (pre-created; support cannot register)
    supports = []
    for i in range(1, 6):
        name = f"Support {i}"
        email = f"support{i}@example.com"
        phone = f"+1-666-100{10 + i}"
        password = "SupportPass123!"  # seeded support password
        h, salt = hash_password(password)
        supports.append((name, email, phone, 'support', h, salt, datetime.utcnow()))

    # Insert clients then supports
    for row in clients + supports:
        try:
            cursor.execute(add_user, row)
        except mysql.connector.IntegrityError:
            # may already exist; skip
            pass

    cnx.commit()
    cursor.close()
    cnx.close()
    print("Seeding finished. 15 clients and 5 supports created (if not already present).")

if __name__ == "__main__":
    print("Creating DB and tables...")
    create_db_and_tables()
    print("Seeding users...")
    seed_users()
    print("Done. Please update DB_CONFIG in this script or in app.py as needed.")
