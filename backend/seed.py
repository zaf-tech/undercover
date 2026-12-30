"""Reset the database to the business data in data/: uv run -m backend.seed"""

from backend.db import db_path, reset_db

if __name__ == "__main__":
    reset_db()
    print(f"Reset {db_path()}")
