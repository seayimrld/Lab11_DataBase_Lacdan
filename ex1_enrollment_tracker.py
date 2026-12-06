"""
Additional Exercise 1: Course Enrollment Tracker (CLI)

Many-to-many relationship:
    students  <--  enrollments (junction table)  -->  courses

Requirements covered
    - Input        : student full name, predefined course list, enroll by course ID
    - Calculations : junction table, duplicate check, parameterized queries only
    - Data size    : 10 students, 6 courses, 18 enrollments (sample data)
    - Output       : courses of a student, students of a course,
                     warning on duplicate enrollment attempts
"""

import sqlite3

DB_NAME = "enrollment.db"

conn = sqlite3.connect(DB_NAME)
conn.execute("PRAGMA foreign_keys = ON")   # make SQLite enforce FOREIGN KEYs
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
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS courses (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            course_code TEXT NOT NULL UNIQUE,
            course_name TEXT NOT NULL
        )
    """)
    # Junction table: one row = one student enrolled in one course.
    # UNIQUE(student_id, course_id) makes duplicate enrollments impossible.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS enrollments (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            course_id  INTEGER NOT NULL,
            UNIQUE (student_id, course_id),
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
            FOREIGN KEY (course_id)  REFERENCES courses(id)  ON DELETE CASCADE
        )
    """)
    conn.commit()


def seed_sample_data():
    """Load 10 students, 6 courses and 18 enrollments (only if the DB is empty)."""
    cursor.execute("SELECT COUNT(*) FROM students")
    if cursor.fetchone()[0] > 0:
        return

    students = [
        ("Anna Reyes",), ("Carlos Dela Cruz",), ("Mika Santos",),
        ("Lea Mendoza",), ("Paolo Ramirez",), ("Sofia Garcia",),
        ("Miguel Torres",), ("Bianca Flores",), ("Rafael Cruz",),
        ("Isabel Navarro",),
    ]
    courses = [
        ("CS101",   "Computer Programming 1"),
        ("MATH201", "Differential Equations"),
        ("ECE301",  "Electronics 1"),
        ("PHYS101", "Physics for Engineers"),
        ("ENG101",  "Technical Writing"),
        ("ECE302",  "Digital Logic Design"),
    ]
    # (student_id, course_id)
    enrollments = [
        (1, 1), (1, 3), (1, 6),
        (2, 1), (2, 2),
        (3, 1), (3, 4), (3, 5),
        (4, 2), (4, 3),
        (5, 1), (5, 6),
        (6, 3), (6, 4),
        (7, 5), (8, 1),
        (9, 2), (10, 6),
    ]

    cursor.executemany("INSERT INTO students (full_name) VALUES (?)", students)
    cursor.executemany(
        "INSERT INTO courses (course_code, course_name) VALUES (?, ?)", courses
    )
    cursor.executemany(
        "INSERT INTO enrollments (student_id, course_id) VALUES (?, ?)", enrollments
    )
    conn.commit()
    print("Sample data loaded: 10 students, 6 courses, 18 enrollments.")


# ----------------------------------------------------------------------
# 2. Helpers
# ----------------------------------------------------------------------
def ask_int(prompt):
    """Ask for an integer; return None if the input is not a number."""
    value = input(prompt).strip()
    if value.isdigit():
        return int(value)
    print("[ERROR] Please enter a number.")
    return None


def get_student(student_id):
    cursor.execute("SELECT id, full_name FROM students WHERE id = ?", (student_id,))
    return cursor.fetchone()


def get_course(course_id):
    cursor.execute(
        "SELECT id, course_code, course_name FROM courses WHERE id = ?", (course_id,)
    )
    return cursor.fetchone()


def is_already_enrolled(student_id, course_id):
    cursor.execute(
        "SELECT 1 FROM enrollments WHERE student_id = ? AND course_id = ?",
        (student_id, course_id),
    )
    return cursor.fetchone() is not None


# ----------------------------------------------------------------------
# 3. Menu actions
# ----------------------------------------------------------------------
def show_students():
    cursor.execute("SELECT id, full_name FROM students ORDER BY id")
    print("\n--- STUDENTS ---")
    print(f"{'ID':<4} Full Name")
    for sid, name in cursor.fetchall():
        print(f"{sid:<4} {name}")


def show_courses():
    cursor.execute("SELECT id, course_code, course_name FROM courses ORDER BY id")
    print("\n--- AVAILABLE COURSES ---")
    print(f"{'ID':<4} {'Code':<9} Course Name")
    for cid, code, name in cursor.fetchall():
        print(f"{cid:<4} {code:<9} {name}")


def add_student():
    full_name = input("Enter student full name: ").strip()
    if not full_name:
        print("[ERROR] Name cannot be empty.")
        return
    try:
        cursor.execute("INSERT INTO students (full_name) VALUES (?)", (full_name,))
        conn.commit()
        print(f"Student '{full_name}' registered with ID {cursor.lastrowid}.")
    except sqlite3.IntegrityError:
        print(f"[WARNING] A student named '{full_name}' already exists.")


def enroll_student():
    show_students()
    student_id = ask_int("\nEnter student ID: ")
    if student_id is None:
        return
    student = get_student(student_id)
    if student is None:
        print("[ERROR] No student with that ID.")
        return

    show_courses()
    raw = input("\nEnter course ID(s) to enroll in (separate with commas): ")
    ids = [part.strip() for part in raw.split(",") if part.strip()]
    if not ids:
        print("[ERROR] No course ID entered.")
        return

    for item in ids:
        if not item.isdigit():
            print(f"[ERROR] '{item}' is not a valid course ID.")
            continue
        course = get_course(int(item))
        if course is None:
            print(f"[ERROR] Course ID {item} does not exist.")
            continue

        # Duplicate check BEFORE inserting
        if is_already_enrolled(student[0], course[0]):
            print(
                f"[WARNING] Duplicate enrollment: {student[1]} is already "
                f"enrolled in {course[1]} ({course[2]})."
            )
            continue

        try:
            cursor.execute(
                "INSERT INTO enrollments (student_id, course_id) VALUES (?, ?)",
                (student[0], course[0]),
            )
            conn.commit()
            print(f"Enrolled {student[1]} in {course[1]} ({course[2]}).")
        except sqlite3.IntegrityError:
            # Second line of defense: the UNIQUE constraint in the table
            print(f"[WARNING] Duplicate enrollment blocked by the database for {course[1]}.")


def list_courses_of_student():
    show_students()
    student_id = ask_int("\nEnter student ID: ")
    if student_id is None:
        return
    student = get_student(student_id)
    if student is None:
        print("[ERROR] No student with that ID.")
        return

    cursor.execute("""
        SELECT c.course_code, c.course_name
        FROM enrollments e
        JOIN courses c ON e.course_id = c.id
        WHERE e.student_id = ?
        ORDER BY c.course_code
    """, (student_id,))
    rows = cursor.fetchall()

    print(f"\nCourses of {student[1]}:")
    if not rows:
        print("  (not enrolled in any course)")
    for code, name in rows:
        print(f"  - {code}: {name}")
    print(f"Total: {len(rows)} course(s)")


def list_students_in_course():
    show_courses()
    course_id = ask_int("\nEnter course ID: ")
    if course_id is None:
        return
    course = get_course(course_id)
    if course is None:
        print("[ERROR] No course with that ID.")
        return

    cursor.execute("""
        SELECT s.id, s.full_name
        FROM enrollments e
        JOIN students s ON e.student_id = s.id
        WHERE e.course_id = ?
        ORDER BY s.full_name
    """, (course_id,))
    rows = cursor.fetchall()

    print(f"\nStudents enrolled in {course[1]} ({course[2]}):")
    if not rows:
        print("  (no students enrolled)")
    for sid, name in rows:
        print(f"  - [{sid}] {name}")
    print(f"Total: {len(rows)} student(s)")


def show_summary():
    cursor.execute("SELECT COUNT(*) FROM students")
    n_students = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM courses")
    n_courses = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM enrollments")
    n_enrollments = cursor.fetchone()[0]
    print(f"\nStudents: {n_students} | Courses: {n_courses} | Enrollments: {n_enrollments}")


# ----------------------------------------------------------------------
# 4. Main menu loop
# ----------------------------------------------------------------------
def main():
    create_tables()
    seed_sample_data()

    while True:
        print("\n=========== COURSE ENROLLMENT TRACKER ===========")
        print("1. Register a new student")
        print("2. View all courses")
        print("3. View all students")
        print("4. Enroll a student in course(s)")
        print("5. List all courses of a student")
        print("6. List all students in a course")
        print("7. Show totals")
        print("0. Exit")
        choice = input("Choose an option: ").strip()

        if choice == "1":
            add_student()
        elif choice == "2":
            show_courses()
        elif choice == "3":
            show_students()
        elif choice == "4":
            enroll_student()
        elif choice == "5":
            list_courses_of_student()
        elif choice == "6":
            list_students_in_course()
        elif choice == "7":
            show_summary()
        elif choice == "0":
            break
        else:
            print("[ERROR] Invalid option. Try again.")

    cursor.close()
    conn.close()
    print("Goodbye! Database connection closed.")


if __name__ == "__main__":
    main()
