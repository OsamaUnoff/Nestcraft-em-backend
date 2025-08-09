#!/usr/bin/env python3
import sqlite3
from pathlib import Path

# Find the database file
possible_db_files = [
    Path("instance/nestcraft.db"),
    Path("instance/nestcraft_dev.db"),
    Path("instance/nestcraft_email_marketing.db")
]

db_path = None
for db_file in possible_db_files:
    if db_file.exists():
        db_path = db_file
        break

if not db_path:
    print("No database file found!")
    exit(1)

print(f"Using database: {db_path}")

# Connect to database
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Check all tables
cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = [row[0] for row in cursor.fetchall()]
print(f"All tables: {tables}")

# Check recipient-related tables
recipient_tables = [t for t in tables if 'recipient' in t.lower()]
print(f"\nRecipient-related tables: {recipient_tables}")

for table in recipient_tables:
    print(f"\n=== {table} table structure ===")
    cursor.execute(f"PRAGMA table_info({table})")
    columns = cursor.fetchall()
    for col in columns:
        print(f"  - {col[1]}: {col[2]} (nullable: {col[3]}, default: {col[4]})")

conn.close()
