"""
One-off script to create an ADMIN user.

Usage (inside the running api container):
    docker compose exec api python scripts/create_admin.py

Or locally (with venv activated and DATABASE_URL pointing at your DB):
    python scripts/create_admin.py
"""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.core.database import SessionLocal  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.models.user import User, UserRole  # noqa: E402


def create_admin(email: str, password: str, business_name: str = "PayFlow Admin") -> None:
    db = SessionLocal()
    try:
        existing = db.query(User).filter(User.email == email).first()
        if existing:
            print(f"User with email '{email}' already exists (id={existing.id}, role={existing.role}).")
            if existing.role != UserRole.ADMIN:
                existing.role = UserRole.ADMIN
                db.add(existing)
                db.commit()
                print(f"Promoted existing user '{email}' to ADMIN.")
            return

        admin = User(
            email=email,
            hashed_password=hash_password(password),
            business_name=business_name,
            role=UserRole.ADMIN,
            is_active=True,
        )
        db.add(admin)
        db.commit()
        db.refresh(admin)
        print(f"Admin user created successfully: id={admin.id} email={admin.email}")
    finally:
        db.close()


if __name__ == "__main__":
    print("=== PayFlow AI — Create Admin User ===")
    email = input("Admin email [admin@payflow.ai]: ").strip() or "admin@payflow.ai"
    password = input("Admin password [Admin@12345]: ").strip() or "Admin@12345"
    create_admin(email, password)
