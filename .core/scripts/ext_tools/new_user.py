import sqlite3
from pathlib import Path

from misc.timemaster import curr_date_time


with sqlite3.connect("../job_records.db") as conn:
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='users'").fetchone():
        print("The users table does not exist")
        exit()

    name = input("New user name: ").strip().lower().replace(" ", "_")

    try:
        conn.execute("INSERT INTO users (name, created_at) VALUES (?, ?)", (name, curr_date_time()))
        print("User created successfully")
    except sqlite3.IntegrityError:
        print("User already exists")