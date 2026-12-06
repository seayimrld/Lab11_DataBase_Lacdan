"""
Additional Exercise 2: Attendance Recording System (CLI)

Requirements covered
    - Input        : student name or ID, date, status (Present / Absent)
    - Calculations : attendance stored in a related table (FOREIGN KEY to students),
                     filter by student or by date, SQLite DATE() for date processing
    - Output       : formatted attendance reports printed in the terminal
"""

import sqlite3

DB_NAME = "attendance.db"

conn = sqlite3.connect(DB_NAME)
conn.execute("PRAGMA foreign_keys = ON")
cursor = conn.cursor()


# ----------------------------------------------------------------------
# 1. Database setup
# ----------------------------------------------------------------------
def create_tables():
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL UNIQUE COLLATE NOCASE
        )
    """)
    # Related table: many attendance rows belong to one student.
    # UNIQUE(student_id, attendance_date) = one record per student per day.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS attendance (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id      INTEGER NOT NULL,
            attendance_date TEXT    NOT NULL,
            status          TEXT    NOT NULL CHECK (status IN ('Present', 'Absent')),
            UNIQUE (student_id, attendance_date),
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
        )
    """)
    conn.commit()


def seed_sample_data():
    """Add 5 students and a few attendance records (only if the DB is empty)."""
    cursor.execute("SELECT COUNT(*) FROM students")
    if cursor.fetchone()[0] > 0:
        return

    cursor.executemany(
        "INSERT INTO students (full_name) VALUES (?)",
        [("Anna Reyes",), ("Carlos Dela Cruz",), ("Mika Santos",),
         ("Lea Mendoza",), ("Paolo Ramirez",)],
    )
    records = [
        (1, "2026-11-23", "Present"), (2, "2026-11-23", "Present"),
        (3, "2026-11-23", "Absent"),  (4, "2026-11-23", "Present"),
        (5, "2026-11-23", "Present"),
        (1, "2026-11-24", "Present"), (2, "2026-11-24", "Absent"),
        (3, "2026-11-24", "Present"), (4, "2026-11-24", "Present"),
        (5, "2026-11-24", "Absent"),
    ]
    # DATE(?) normalizes the date text using SQLite's date function
    cursor.executemany(
        "INSERT INTO attendance (student_id, attendance_date, status) "
        "VALUES (?, DATE(?), ?)",
        [(sid, d, s) for sid, d, s in records],
    )
    conn.commit()
    print("Sample data loaded: 5 students and 10 attendance records.")


# ----------------------------------------------------------------------
# 2. Helpers
# ----------------------------------------------------------------------
def normalize_date(text):
    """
    Use SQLite's DATE() to validate/normalize a date.
    Blank input = today's date. Returns 'YYYY-MM-DD' or None if invalid.
    """
    text = text.strip()
    if text == "":
        cursor.execute("SELECT DATE('now', 'localtime')")
    else:
        cursor.execute("SELECT DATE(?)", (text,))
    return cursor.fetchone()[0]          # DATE() returns NULL (None) if invalid


def find_student(keyword):
    """Find a student by ID (digits) or by full or partial name."""
    keyword = keyword.strip()
    if keyword.isdigit():
        cursor.execute(
            "SELECT id, full_name FROM students WHERE id = ?", (int(keyword),)
        )
    else:
        cursor.execute(
            "SELECT id, full_name FROM students WHERE full_name LIKE ?",
            ("%" + keyword + "%",),
        )
    matches = cursor.fetchall()

    if not matches:
        print("[ERROR] No student found.")
        return None
    if len(matches) > 1:
        print("[ERROR] More than one student matches. Be more specific or use the ID:")
        for sid, name in matches:
            print(f"   {sid}: {name}")
        return None
    return matches[0]


def ask_status():
    value = input("Status (P = Present, A = Absent): ").strip().lower()
    if value in ("p", "present"):
        return "Present"
    if value in ("a", "absent"):
        return "Absent"
    print("[ERROR] Status must be Present or Absent.")
    return None


# ----------------------------------------------------------------------
# 3. Menu actions
# ----------------------------------------------------------------------
def list_students():
    cursor.execute("SELECT id, full_name FROM students ORDER BY id")
    print("\n--- STUDENTS ---")
    print(f"{'ID':<4} Full Name")
    for sid, name in cursor.fetchall():
        print(f"{sid:<4} {name}")


def add_student():
    name = input("Enter student full name: ").strip()
    if not name:
        print("[ERROR] Name cannot be empty.")
        return
    try:
        cursor.execute("INSERT INTO students (full_name) VALUES (?)", (name,))
        conn.commit()
        print(f"Student '{name}' added with ID {cursor.lastrowid}.")
    except sqlite3.IntegrityError:
        print(f"[WARNING] '{name}' already exists.")


def mark_attendance():
    student = find_student(input("Enter student name or ID: "))
    if student is None:
        return

    date = normalize_date(input("Enter date (YYYY-MM-DD, blank = today): "))
    if date is None:
        print("[ERROR] Invalid date. Use the format YYYY-MM-DD, e.g. 2026-11-30.")
        return

    status = ask_status()
    if status is None:
        return

    # Insert, or update if this student already has a record for that date
    cursor.execute("""
        INSERT INTO attendance (student_id, attendance_date, status)
        VALUES (?, DATE(?), ?)
        ON CONFLICT (student_id, attendance_date)
        DO UPDATE SET status = excluded.status
    """, (student[0], date, status))
    conn.commit()
    print(f"Recorded: {student[1]} was {status} on {date}.")


def print_records(rows):
    if not rows:
        print("  (no records found)")
        return
    print(f"  {'Date':<12} {'Student':<20} Status")
    for date, name, status in rows:
        print(f"  {date:<12} {name:<20} {status}")
    print(f"  Total records: {len(rows)}")


def view_by_student():
    student = find_student(input("Enter student name or ID: "))
    if student is None:
        return
    cursor.execute("""
        SELECT a.attendance_date, s.full_name, a.status
        FROM attendance a
        JOIN students s ON a.student_id = s.id
        WHERE s.id = ?
        ORDER BY a.attendance_date
    """, (student[0],))
    print(f"\nAttendance record of {student[1]}:")
    print_records(cursor.fetchall())


def view_by_date():
    date = normalize_date(input("Enter date (YYYY-MM-DD, blank = today): "))
    if date is None:
        print("[ERROR] Invalid date. Use the format YYYY-MM-DD.")
        return
    cursor.execute("""
        SELECT a.attendance_date, s.full_name, a.status
        FROM attendance a
        JOIN students s ON a.student_id = s.id
        WHERE a.attendance_date = DATE(?)
        ORDER BY s.full_name
    """, (date,))
    print(f"\nAttendance on {date}:")
    print_records(cursor.fetchall())


def view_date_range():
    start = normalize_date(input("Start date (YYYY-MM-DD): "))
    end = normalize_date(input("End date   (YYYY-MM-DD): "))
    if start is None or end is None:
        print("[ERROR] Invalid date.")
        return
    cursor.execute("""
        SELECT a.attendance_date, s.full_name, a.status
        FROM attendance a
        JOIN students s ON a.student_id = s.id
        WHERE a.attendance_date BETWEEN DATE(?) AND DATE(?)
        ORDER BY a.attendance_date, s.full_name
    """, (start, end))
    print(f"\nAttendance from {start} to {end}:")
    print_records(cursor.fetchall())


def attendance_summary():
    cursor.execute("""
        SELECT s.full_name,
               SUM(CASE WHEN a.status = 'Present' THEN 1 ELSE 0 END) AS present,
               SUM(CASE WHEN a.status = 'Absent'  THEN 1 ELSE 0 END) AS absent,
               COUNT(a.id) AS total
        FROM students s
        LEFT JOIN attendance a ON a.student_id = s.id
        GROUP BY s.id
        ORDER BY s.full_name
    """)
    print("\n--- ATTENDANCE SUMMARY ---")
    print(f"{'Student':<20} {'Present':>7} {'Absent':>7} {'Total':>6} {'Rate':>7}")
    for name, present, absent, total in cursor.fetchall():
        present = present or 0
        absent = absent or 0
        rate = f"{present / total * 100:.0f}%" if total else "n/a"
        print(f"{name:<20} {present:>7} {absent:>7} {total:>6} {rate:>7}")


# ----------------------------------------------------------------------
# 4. Main menu loop
# ----------------------------------------------------------------------
def main():
    create_tables()
    seed_sample_data()

    while True:
        print("\n=========== ATTENDANCE RECORDING SYSTEM ===========")
        print("1. Add a student")
        print("2. List students")
        print("3. Mark attendance")
        print("4. View attendance by student")
        print("5. View attendance by date")
        print("6. View attendance by date range")
        print("7. Attendance summary")
        print("0. Exit")
        choice = input("Choose an option: ").strip()

        if choice == "1":
            add_student()
        elif choice == "2":
            list_students()
        elif choice == "3":
            mark_attendance()
        elif choice == "4":
            view_by_student()
        elif choice == "5":
            view_by_date()
        elif choice == "6":
            view_date_range()
        elif choice == "7":
            attendance_summary()
        elif choice == "0":
            break
        else:
            print("[ERROR] Invalid option. Try again.")

    cursor.close()
    conn.close()
    print("Goodbye! Database connection closed.")


if __name__ == "__main__":
    main()
