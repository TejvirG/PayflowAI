#!/bin/sh
set -e

echo "Waiting for PostgreSQL to become available..."
python - <<'PYEOF'
import time
import sys
import psycopg2
import os

url = os.environ.get("DATABASE_URL", "")
# Convert SQLAlchemy URL to a plain psycopg2-compatible DSN
dsn = url.replace("postgresql+psycopg2://", "postgresql://")

for attempt in range(30):
    try:
        conn = psycopg2.connect(dsn)
        conn.close()
        print("Database is available.")
        sys.exit(0)
    except Exception as exc:
        print(f"DB not ready yet (attempt {attempt + 1}/30): {exc}")
        time.sleep(2)

print("Could not connect to the database in time.")
sys.exit(1)
PYEOF

echo "Running Alembic migrations..."
alembic upgrade head

echo "Starting PayFlow AI server..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
