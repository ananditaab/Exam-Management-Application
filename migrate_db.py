import sqlite3
from datetime import datetime
from pathlib import Path

from config import Config


def migrate_database():
    database_path = Path(Config.DATABASE).resolve()

    if not database_path.is_file():
        raise FileNotFoundError(
            f"Database not found: {database_path}\n"
            "Check Config.DATABASE before continuing."
        )

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    backup_path = database_path.with_name(
        f"{database_path.stem}_backup_{timestamp}.db"
    )

    connection = sqlite3.connect(str(database_path), timeout=30)

    try:
        columns = {
            row[1]
            for row in connection.execute(
                'PRAGMA table_info("users")'
            ).fetchall()
        }

        if not columns:
            raise RuntimeError(
                "The configured database does not contain a users table."
            )

        print(f"Database: {database_path}")

        if "class" in columns:
            print("The users.class column already exists.")
            print("No changes were required.")
            return

        with sqlite3.connect(str(backup_path)) as backup:
            connection.backup(backup)

        print(f"Backup saved: {backup_path}")

        with connection:
            connection.execute(
                'ALTER TABLE "users" ADD COLUMN "class" TEXT'
            )

        updated_columns = {
            row[1]
            for row in connection.execute(
                'PRAGMA table_info("users")'
            ).fetchall()
        }

        if "class" not in updated_columns:
            raise RuntimeError("Migration verification failed.")

        print("Migration completed: users.class was added.")
        print("Existing accounts and application data were preserved.")

    finally:
        connection.close()


if __name__ == "__main__":
    migrate_database()