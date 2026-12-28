"""CLI utility to create or update an admin user password in SQLite."""
import getpass
import os
from werkzeug.security import generate_password_hash
from app import app
from database import get_db


def create_or_update_admin():
    username = os.environ.get("ADMIN_USERNAME", "admin").strip() or "admin"
    password = os.environ.get("ADMIN_PASSWORD")
    if not password:
        password = getpass.getpass(f"Enter new password for '{username}' (min 6 chars): ")

    if len(password) < 6:
        raise ValueError("Password must be at least 6 characters long.")

    password_hash = generate_password_hash(password)
    with app.app_context():
        db = get_db()
        existing = db.execute(
            "SELECT id FROM admins WHERE username = ?", (username,)
        ).fetchone()
        if existing:
            db.execute(
                "UPDATE admins SET password_hash = ? WHERE id = ?",
                (password_hash, existing["id"]),
            )
            print(f"Updated password for admin '{username}'.")
        else:
            db.execute(
                "INSERT INTO admins (username, password_hash, full_name) VALUES (?, ?, ?)",
                (username, password_hash, "Pappu Singhara Admin"),
            )
            print(f"Created admin '{username}'.")
        db.commit()


if __name__ == "__main__":
    create_or_update_admin()
