"""Writes the .env settings file (called by setup.bat). Keeps an existing SECRET_KEY and admin login."""
import os
import secrets
import urllib.parse
from pathlib import Path

env = Path(__file__).resolve().parent.parent / ".env"
old = {}
if env.exists():
    for line in env.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            old[k.strip()] = v.strip()

password = urllib.parse.quote(os.environ.get("PGPASSWORD", ""), safe="")
key = old.get("SECRET_KEY", "")
if len(key) < 32 or " " in key:
    key = secrets.token_hex(32)

env.write_text(
    f"DATABASE_URL=postgresql://postgres:{password}@localhost:5432/maruthi700\n"
    f"SECRET_KEY={key}\n"
    f"# Admin login for http://localhost:9000 - change with change-admin-password.bat\n"
    f"ADMIN_USER={old.get('ADMIN_USER', 'janaradan891@gmail.com')}\n"
    f"ADMIN_PASSWORD={old.get('ADMIN_PASSWORD', 'admin123')}\n",
    encoding="utf-8",
)
print("Settings saved to .env")
