"""Changes the admin username and password in .env (called by change-admin-password.bat)."""
import getpass
import re
from pathlib import Path

env = Path(__file__).resolve().parent.parent / ".env"
if not env.exists():
    print("Please double-click setup.bat first.")
    raise SystemExit(1)
lines = env.read_text(encoding="utf-8").splitlines()
cur_user = next((l.split("=", 1)[1] for l in lines if l.startswith("ADMIN_USER=")), "admin")

print(f"\nCurrent admin username: {cur_user}")
user = input("New admin username (press Enter to keep it): ").strip() or cur_user
if not re.fullmatch(r"[A-Za-z0-9_.@-]{3,40}", user):
    print("Use 3-40 letters, numbers or _ . @ -")
    raise SystemExit(1)
print("\nType the new admin password (at least 6 characters). Nothing shows while you type - that's normal.")
while True:
    pw = getpass.getpass("New admin password: ")
    if len(pw) < 6 or any(c in pw for c in "\r\n"):
        print("Too short - use at least 6 characters.\n")
        continue
    if getpass.getpass("Type it again: ") != pw:
        print("The two passwords don't match. Try again.\n")
        continue
    break

lines = [l for l in lines if not l.startswith(("ADMIN_USER=", "ADMIN_PASSWORD="))]
lines += [f"ADMIN_USER={user}", f"ADMIN_PASSWORD={pw}"]
env.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"\nDone. Close the run window and double-click run.bat again.")
print(f"Then log in at http://localhost:9000 as {user} with the new password.")
