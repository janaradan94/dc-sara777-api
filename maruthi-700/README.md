# DC SARA777 – Shop with wallet + Admin page

Users register, add money to their wallet by scanning the shop's QR, buy items (any price, any quantity)
and withdraw to their bank. The admin approves deposits, pays withdrawals, changes the scanner and can
add or cut wallet money.

**Stack (all free):** Python 3.11+ · FastAPI · PostgreSQL 14+ · plain HTML/JS.

## Quick start on Windows (no typing)

Install first (once): **Python 3.12** (tick "Add python.exe to PATH") and **PostgreSQL** (remember its password).

1. Unzip and open the inner `maruthi-700` folder (it contains `setup.bat`).
2. Double-click **`setup.bat`** – type your PostgreSQL password when asked. (Once only.)
3. Double-click **`run.bat`** – it starts the **user app** and the **admin app** (a second black window) and opens both. Keep both windows open.
4. Admin: log in at **http://localhost:9000** with username **admin**, password **admin123**.
5. Change the admin password: double-click **`change-admin-password.bat`**, then restart `run.bat`.

Next time, only step 3.

**Forgot the PostgreSQL password?** Right-click **`reset-postgres-password.bat`** → *Run as administrator*,
choose a new password, then run `setup.bat` with it. Your data is kept.

## Two separate apps

| App | Address | Who can open it | What |
| --- | --- | --- | --- |
| **User app** | `http://localhost:8000` | This computer, phones on the Wi-Fi, `phone-link.bat` | Register, log in, wallet, deposit, withdraw, shop, My orders, My wallet |
| **Admin app** | `http://localhost:9000` | **Only this computer** | Dashboard, deposits, withdrawals, scanner, users (add / cut money), orders |

The user app has **no admin page and no admin functions** – customers can't reach the admin even if they
guess an address. Both apps use the same PostgreSQL database, so the admin sees everything users do at once.

API docs for developers: `http://localhost:8000/docs` (user) and `http://localhost:9000/docs` (admin).

*Want to open the admin app from another computer in the shop?* In `run.bat` change
`--host 127.0.0.1 --port 9000` to `--host 0.0.0.0 --port 9000`. Only do this on a network you trust.

Phones on the same Wi-Fi: `run.bat` prints links like `http://192.168.1.5:8000`.
For phones on mobile data, double-click **`phone-link.bat`** and share the `https://….trycloudflare.com` link
(the admin app is never shared this way).

## How the money moves

| Action | Wallet |
| --- | --- |
| User sends a deposit request (amount + UTR) | No change until the admin approves |
| Admin **Approves** a deposit | + amount |
| Admin **Rejects** a deposit | No change |
| User places an order (price × number of items) | − total (only if the balance is enough) |
| User requests a withdrawal (with bank details) | − amount straight away (held) |
| Admin taps **Paid** (after sending the money from the bank) | No change (already held) |
| Admin taps **Reject & return** | + amount back |
| Admin **Add money** / **Cut money** with a reason | + / − amount; the user sees the reason in *My wallet* |

- Balances are changed only on the server, inside database transactions, so they can never go below zero
  and two clicks at once can't pay twice.
- The same UTR / transaction ID can't be submitted twice (unless the first one was rejected).
- Changing the admin password logs the admin out on every device.

## The admin page

- **Top:** pending deposits, pending withdrawals, orders, users, money in all wallets. Refreshes every 10 seconds.
- **All activity:** registrations, deposits, withdrawals, orders and admin add/cut, newest first.
- **Deposits:** pending ones first, with **Approve** / **Reject**.
- **Withdrawals:** name, account number, bank, IFSC and amount, with **Paid** / **Reject & return**.
- **Scanner:** upload a new QR image (PNG/JPG, under 3 MB) and UPI ID any time – users see it at once.
- **Users:** name, mobile, email, balance, orders, join date, and **Add / Cut money**.
- **Orders:** who bought what, price, number of items, total.

## Forgot a user's password

Double-click **`reset-password.bat`**, type the user's mobile number, then the new password twice
(nothing shows while typing - that's normal).

## Run in VS Code (Windows)

1. **File → Open Folder** on the folder that contains `requirements.txt`.
2. Run `setup.bat` once (or do it by hand):
   ```cmd
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   "C:\Program Files\PostgreSQL\16\bin\createdb.exe" -U postgres maruthi700
   "C:\Program Files\PostgreSQL\16\bin\psql.exe" -U postgres -d maruthi700 -f db\schema.sql
   copy .env.example .env
   ```
   then edit `.env` (PostgreSQL password, a random `SECRET_KEY`, admin login).
3. Press **F5** and pick **User + Admin** (or run `uvicorn app.main:user_app --port 8000` and `uvicorn app.main:admin_app --port 9000`).
4. `requests.http` has ready-made API calls for the REST Client extension.

## Run on a server

```bash
# .env next to docker-compose.yml:
#   DB_PASSWORD=...  SECRET_KEY=...(32+ chars)  ADMIN_USER=admin  ADMIN_PASSWORD=...
docker compose up -d
```
The user app is on port 8000 (put it behind HTTPS, for example Caddy or Nginx). The admin app listens only on
the server itself (`127.0.0.1:9000`); reach it with `ssh -L 9000:localhost:9000 you@server` and open http://localhost:9000.

## Files

| Path | What it is |
| --- | --- |
| `db/schema.sql` | Tables `app_user`, `deposit`, `withdrawal`, `purchase_order`, `wallet_adjustment`, `app_setting` |
| `app/main.py` | Both apps: `user_app` (port 8000) and `admin_app` (port 9000) |
| `app/security.py` | Password hashing and login tokens |
| `app/static/user/` | User app screens (`index.html`, `ui.css`) |
| `app/static/admin/` | Admin app screens (`index.html`, `ui.css`) |
| `setup.bat`, `run.bat` | One-time setup, then start both apps |
| `change-admin-password.bat` | Change the admin username / password |
| `reset-password.bat` | Set a new password for a user |
| `reset-postgres-password.bat` | Reset a forgotten PostgreSQL password |
| `phone-link.bat` | Temporary https link for phones on mobile data |
| `requests.http` | API calls for the VS Code REST Client |

## Before real customers

Taking real money needs more than this app: a registered business, a payment gateway or bank-verified UPI
for deposits, and checking what RBI rules apply to holding customer money in a wallet.
