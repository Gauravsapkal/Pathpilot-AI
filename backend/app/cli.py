import argparse
import sys

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.auth import User


def create_admin(email: str, password: str, role: str) -> int:
    """Provision an admin or super_admin account securely via CLI."""
    if role not in ("admin", "super_admin"):
        print("Role must be 'admin' or 'super_admin'", file=sys.stderr)
        return 1
    if len(password) < 10:
        print("Password must be at least 10 characters", file=sys.stderr)
        return 1

    normalized_email = email.strip().lower()
    with SessionLocal() as db:
        existing = db.scalar(select(User).where(User.email == normalized_email))
        if existing is not None:
            print(f"User {normalized_email} already exists", file=sys.stderr)
            return 1
        admin_user = User(
            email=normalized_email,
            password_hash=hash_password(password),
            role=role,
            is_verified=True,
            is_active=True,
            age_confirmed=True,
            ai_data_consent=False,
        )
        db.add(admin_user)
        db.commit()
        print(f"Created {role} account for {normalized_email}")
        return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="pathpilot-cli")
    sub = parser.add_subparsers(dest="command", required=True)

    admin_cmd = sub.add_parser("create-admin", help="Create an admin or super_admin user")
    admin_cmd.add_argument("--email", required=True)
    admin_cmd.add_argument("--password", required=True)
    admin_cmd.add_argument("--role", default="admin", choices=["admin", "super_admin"])

    args = parser.parse_args()
    if args.command == "create-admin":
        return create_admin(args.email, args.password, args.role)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
