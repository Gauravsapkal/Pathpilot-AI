import argparse
import sys

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.auth import User
from app.services.job_sync_service import sync_all_enabled_sources, sync_job_source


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


def sync_jobs_cmd(source: str, force: bool) -> int:
    """Synchronize configured job sources into PostgreSQL."""
    with SessionLocal() as db:
        logs = (
            sync_all_enabled_sources(db)
            if source == "all"
            else [sync_job_source(db, source, force=force)]
        )
        for log in logs:
            print(
                f"status={log.status} fetched={log.fetched_count} "
                f"inserted={log.inserted_count} updated={log.updated_count} "
                f"expired={log.expired_count}"
            )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="pathpilot-cli")
    sub = parser.add_subparsers(dest="command", required=True)

    admin_cmd = sub.add_parser("create-admin", help="Create an admin or super_admin user")
    admin_cmd.add_argument("--email", required=True)
    admin_cmd.add_argument("--password", required=True)
    admin_cmd.add_argument("--role", default="admin", choices=["admin", "super_admin"])

    sync_cmd = sub.add_parser("sync-jobs", help="Synchronize external job sources")
    sync_cmd.add_argument(
        "--source",
        default="all",
        choices=["all", "himalayas", "greenhouse", "lever", "adzuna"],
    )
    sync_cmd.add_argument("--force", action="store_true")

    args = parser.parse_args()
    if args.command == "create-admin":
        return create_admin(args.email, args.password, args.role)
    if args.command == "sync-jobs":
        return sync_jobs_cmd(args.source, args.force)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
