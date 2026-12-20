"""Sets a new password for a registered user (called by reset-password.bat)."""
import getpass
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
import psycopg

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
sys.path.insert(0, str(ROOT))
from app.security import hash_password  # noqa: E402  (needs SECRET_KEY from .env)

try:
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
except Exception as e:
    print("Could not connect to the database. Run setup.bat first.\n", e)
    sys.exit(1)

users = conn.execute("SELECT mobile, full_name, balance FROM app_user ORDER BY created_at").fetchall()
if not users:
    print("Nobody has registered yet. Register on http://localhost:8000 first.")
    sys.exit(1)
print("\nRegistered users:")
for mobile, name, bal in users:
    print(f"  {mobile:<12} {name:<30} Rs {bal}")

mobile = input("\nType the mobile number whose password you want to change: ").strip()
user = conn.execute("SELECT full_name FROM app_user WHERE mobile = %s", (mobile,)).fetchone()
if not user:
    print(f"\nNo user with mobile {mobile}.")
    sys.exit(1)

print("\nType the new password (at least 4 characters). Nothing shows on screen while you type - that's normal.")
while True:
    pw = getpass.getpass("New password: ")
    if len(pw) < 4:
        print("Too short - use at least 4 characters.\n")
        continue
    if getpass.getpass("Type it again: ") != pw:
        print("The two passwords don't match. Try again.\n")
        continue
    break

conn.execute("UPDATE app_user SET password_hash = %s, updated_at = now() WHERE mobile = %s", (hash_password(pw), mobile))
print(f"\nDone. {user[0]} can now log in with mobile {mobile} and the new password.")
