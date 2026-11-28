import os
import sqlite3

from werkzeug.security import generate_password_hash

from config import Config


def get_connection():
    os.makedirs(
        os.path.dirname(Config.DATABASE),
        exist_ok=True
    )

    connection = sqlite3.connect(
        Config.DATABASE
    )

    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    return connection


def init_db():
    connection = get_connection()

    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active',
            department TEXT DEFAULT '',
            contact_number TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS courses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            course_code TEXT NOT NULL UNIQUE,
            course_name TEXT NOT NULL,
            description TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'active',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS examinations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            course_id INTEGER NOT NULL,
            examiner_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            exam_type TEXT NOT NULL,
            duration_minutes INTEGER NOT NULL,
            maximum_marks INTEGER NOT NULL,
            slot_creation_start TEXT NOT NULL,
            slot_creation_end TEXT NOT NULL,
            booking_start TEXT NOT NULL,
            booking_end TEXT NOT NULL,
            description TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'draft',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (course_id) REFERENCES courses(id),
            FOREIGN KEY (examiner_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS examination_slots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            examination_id INTEGER NOT NULL,
            examiner_id INTEGER NOT NULL,
            slot_date TEXT NOT NULL,
            start_time TEXT NOT NULL,
            end_time TEXT NOT NULL,
            maximum_capacity INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'available',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (examination_id) REFERENCES examinations(id),
            FOREIGN KEY (examiner_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            examination_id INTEGER NOT NULL,
            slot_id INTEGER NOT NULL,
            rescheduled_from_slot_id INTEGER,
            status TEXT NOT NULL DEFAULT 'booked',
            booking_date TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES users(id),
            FOREIGN KEY (examination_id) REFERENCES examinations(id),
            FOREIGN KEY (slot_id) REFERENCES examination_slots(id)
        );

        CREATE TABLE IF NOT EXISTS rubric_criteria (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            examination_id INTEGER NOT NULL,
            criterion_name TEXT NOT NULL,
            maximum_marks INTEGER NOT NULL,
            weightage REAL,
            description TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'active',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (examination_id) REFERENCES examinations(id)
        );

        CREATE TABLE IF NOT EXISTS evaluations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            booking_id INTEGER NOT NULL,
            examiner_id INTEGER NOT NULL,
            total_marks REAL NOT NULL DEFAULT 0,
            feedback TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'draft',
            published_at TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (booking_id) REFERENCES bookings(id),
            FOREIGN KEY (examiner_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS evaluation_marks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            evaluation_id INTEGER NOT NULL,
            rubric_criteria_id INTEGER NOT NULL,
            awarded_marks REAL NOT NULL,
            feedback TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (evaluation_id) REFERENCES evaluations(id),
            FOREIGN KEY (rubric_criteria_id) REFERENCES rubric_criteria(id)
        );
        """
    )

    connection.commit()
    connection.close()

    print("Database created successfully.")


def create_admin():
    connection = get_connection()

    existing_admin = connection.execute(
        """
        SELECT id
        FROM users
        WHERE email = ?
        """,
        (Config.ADMIN_EMAIL,)
    ).fetchone()

    if existing_admin:
        print("Admin already exists.")
        connection.close()
        return

    connection.execute(
        """
        INSERT INTO users (
            name,
            email,
            password_hash,
            role,
            status,
            department,
            contact_number
        )
        VALUES (?, ?, ?, 'admin', 'active', ?, ?)
        """,
        (
            "Administrator",
            Config.ADMIN_EMAIL,
            generate_password_hash(Config.ADMIN_PASSWORD),
            "Administration",
            ""
        )
    )

    connection.commit()
    connection.close()

    print("Admin created successfully.")


if __name__ == "__main__":
    init_db()
    create_admin()