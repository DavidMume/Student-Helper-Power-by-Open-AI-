"""Inspect the StudentHelper database directly from the command line."""
import sqlite3
import os
from pathlib import Path

app_name = os.environ.get("APP_NAME", "StudentHelper")
db_name  = "studenthelper.db"

# Search project root first, then the frozen-app %APPDATA% location
db_path = Path(db_name)
if not db_path.exists():
    appdata = os.environ.get("APPDATA", "")
    db_path = Path(appdata) / app_name / db_name

if not db_path.exists():
    print(f"Database not found. Expected at one of:")
    print(f"  {Path(db_name).resolve()}")
    print(f"  {Path(os.environ.get('APPDATA', '')) / app_name / db_name}")
else:
    print(f"Reading database from: {db_path}")
    con = sqlite3.connect(db_path)
    print("\n=== STUDENTS ===")
    for row in con.execute("SELECT id, name, email, created_at FROM students"):
        print(row)
    print("\n=== RECENT CHAT LOGS (last 20) ===")
    for row in con.execute("""
        SELECT cl.id, s.name, cl.role, cl.message, cl.timestamp
        FROM chat_logs cl
        JOIN students s ON cl.student_id = s.id
        ORDER BY cl.timestamp DESC LIMIT 20
    """):
        print(row)
    con.close()
