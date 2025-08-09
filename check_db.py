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

# Check tables
cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = [row[0] for row in cursor.fetchall()]
print(f"Tables: {tables}")

# Check campaigns table structure if it exists
if 'campaigns' in tables:
    cursor.execute("PRAGMA table_info(campaigns)")
    columns = cursor.fetchall()
    print("\nCampaigns table columns:")
    for col in columns:
        print(f"  - {col[1]}: {col[2]}")

conn.close()
