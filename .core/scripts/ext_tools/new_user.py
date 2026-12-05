import sqlite3
import sys
from pathlib import Path

from misc.timemaster import curr_date_time


with sqlite3.connect("../../users/job_records.db") as conn:
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='users'").fetchone():
        print("The users table does not exist")
        exit()

    name = input("New user name: ").strip().lower().replace(" ", "_")

    try:
        conn.execute("INSERT INTO users (name, created_at) VALUES (?, ?)", (name, curr_date_time()))
    except sqlite3.IntegrityError:
        print("User already exists")
        sys.exit()

    user_dir = Path("../../users") / name

    for folder in ("config", "output", "latex_aux"):
        (user_dir / folder).mkdir(parents=True, exist_ok=True)

    print("User created successfully")
