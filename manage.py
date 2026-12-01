"""Setup and maintenance commands.  Run: python manage.py <command>"""
import getpass
import os
import secrets
import shutil
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from werkzeug.security import generate_password_hash

from app import create_app, db
from app.util import Invalid, normalize_phone


def create_admin():
    """First Admin, from ADMIN_NAME / ADMIN_PHONE / ADMIN_PASSWORD (asks if missing)."""
    if db.one("SELECT 1 FROM users WHERE is_admin=1 AND active=1"):
        sys.exit("An active Admin already exists. Add more people in the Team screen.")
    name = os.environ.get("ADMIN_NAME") or input("Admin name: ")
    phone = normalize_phone(os.environ.get("ADMIN_PHONE") or input("Admin phone: "))
    password = os.environ.get("ADMIN_PASSWORD") or getpass.getpass("Temporary password: ")
    if not name.strip() or len(password) < 8:
        sys.exit("A name and a password of at least 8 characters are required.")
    db.run("INSERT INTO users(name,phone,password_hash,is_admin) VALUES(?,?,?,1)",
           name.strip(), phone, generate_password_hash(password))
    print(f"Admin created. Log in with {phone}.")


def demo():
    """Sample people and tasks for testing on your own computer only."""
    if os.environ.get("APP_ENV") == "production":
        sys.exit("Demo data is not allowed in production.")
    if db.one("SELECT 1 FROM users"):
        sys.exit("Demo data needs an empty database.")
    password = "demo-" + secrets.token_hex(4)
    people = [("Admin", "9800000001"), ("Content Planner", "9800000002"),
              ("Content Provider", "9800000003"), ("Video Editor", "9800000004"),
              ("IT Support", "9800000005")]
    for index, (name, phone) in enumerate(people):
        db.run("INSERT INTO users(name,phone,password_hash,is_admin,must_change) VALUES(?,?,?,?,0)",
               name, normalize_phone(phone), generate_password_hash(password), int(index == 0))
    deadline = (datetime.now(timezone.utc).replace(microsecond=0) + timedelta(days=3)).isoformat()
    for title, kind, giver, doer in [("Upload restaurant menu photos", 2, 2, 3),
                                     ("Edit salon offer reel", 1, 2, 4),
                                     ("Fix supermarket billing printer", 3, 1, 5)]:
        db.run("INSERT INTO tasks(title,type_id,creator_id,assignee_id,deadline,created_at)"
               " VALUES(?,?,?,?,?,?)", title, kind, giver, doer, deadline, db.now())
    print("Demo password (same for everyone):", password)
    for name, phone in people:
        print(f"  {phone}  {name}")


def backup(app):
    """Consistent copy of the live database; keeps the newest BACKUP_KEEP files."""
    folder = Path(os.environ.get("BACKUP_DIR") or Path(app.config["DATABASE"]).parent / "backups")
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"heshela-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}.db"
    source, copy = sqlite3.connect(app.config["DATABASE"]), sqlite3.connect(target)
    with copy:
        source.backup(copy)
    ok = copy.execute("PRAGMA integrity_check").fetchone()[0]
    source.close()
    copy.close()
    if ok != "ok":
        sys.exit("Backup failed the integrity check.")
    keep = max(1, int(os.environ.get("BACKUP_KEEP", "30")))
    for old in sorted(folder.glob("heshela-*.db"))[:-keep]:
        old.unlink()
    print(target)


def restore(app, name):
    """Stop the web service before running this."""
    source = Path(name)
    if not source.is_file():
        sys.exit("Backup file not found.")
    check = sqlite3.connect(f"file:{source.resolve()}?mode=ro", uri=True)
    try:
        if check.execute("PRAGMA integrity_check").fetchone()[0] != "ok" or not check.execute(
                "SELECT 1 FROM sqlite_master WHERE name='tasks'").fetchone():
            sys.exit("This file is not a healthy Heshela backup.")
    finally:
        check.close()
    live = Path(app.config["DATABASE"])
    if live.exists():
        # Keep a copy of the current data, including anything still in the WAL file.
        old, saved = sqlite3.connect(live), sqlite3.connect(f"{live}.before-restore")
        with saved:
            old.backup(saved)
        old.close()
        saved.close()
    for suffix in ("-wal", "-shm"):
        Path(f"{live}{suffix}").unlink(missing_ok=True)
    shutil.copyfile(source, live)
    print("Restored. Start the services again.")


def main():
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    app = create_app()
    with app.app_context():
        if command == "create-admin":
            create_admin()
        elif command == "demo":
            demo()
        elif command == "backup":
            backup(app)
        elif command == "restore" and len(sys.argv) == 3:
            restore(app, sys.argv[2])
        else:
            sys.exit("Commands: create-admin | demo | backup | restore FILE")


if __name__ == "__main__":
    try:
        main()
    except Invalid as error:
        sys.exit(str(error))
