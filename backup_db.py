"""Create a timestamped backup of the SQLite database."""
from datetime import datetime
import os
import sqlite3
from config import Config


def backup_database():
    src_path = Config.DATABASE_PATH
    if not os.path.exists(src_path):
        raise FileNotFoundError(f"Database not found at {src_path}")

    backup_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "backups")
    os.makedirs(backup_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest_path = os.path.join(backup_dir, f"foodiehub_{timestamp}.db")

    src_conn = sqlite3.connect(src_path)
    dest_conn = sqlite3.connect(dest_path)
    with dest_conn:
        src_conn.backup(dest_conn)
    src_conn.close()
    dest_conn.close()
    print(f"Database backed up to: {dest_path}")
    return dest_path


if __name__ == "__main__":
    backup_database()
