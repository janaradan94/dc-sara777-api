"""DC SARA777 - shop with wallet, deposits, withdrawals and an admin page (FastAPI + PostgreSQL)."""
import hashlib
import hmac
import mimetypes
import os
import re
import random
import urllib.request
import urllib.parse
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv

load_dotenv()

mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/css", ".css")

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from psycopg.errors import UniqueViolation  # noqa: E402
from psycopg.rows import dict_row  # noqa: E402
from psycopg_pool import ConnectionPool  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

from .security import hash_password, make_token, read_token, verify_password  # noqa: E402

DATABASE_URL = os.environ["DATABASE_URL"]
ADMIN_USER = os.environ.get("ADMIN_USER", "janaradan891@gmail.com").strip()
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")
MAX_QR_CHARS = 4_000_000          # scanner image, about 3 MB
MAX_MONEY = Decimal("10000000")   # 1 crore per entry

pool = ConnectionPool(DATABASE_URL, min_size=1, max_size=10, kwargs={"row_factory": dict_row}, open=True)
# Two separate apps share this code and the database:
#   user_app  -> port 8000, for customers (no admin page, no admin API)
#   admin_app -> port 9000, only on this computer
user_api = APIRouter()
admin_api = APIRouter()

# Changing ADMIN_PASSWORD in .env logs the admin out everywhere.
ADMIN_SUBJECT = "admin-" + hashlib.sha256(f"{ADMIN_USER}:{ADMIN_PASSWORD}".encode()).hexdigest()[:16]


# ------------------------------------------------------------------ helpers
def money(value, label="amount") -> Decimal:
    try:
        d = Decimal(str(value)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        raise HTTPException(400, f"Enter a valid {label}")
    if d <= 0 or d > MAX_MONEY:
        raise HTTPException(400, f"Enter a valid {label}")
    return d


def bearer(authorization: str = Header(default="")) -> str:
    token = authorization.removeprefix("Bearer ").strip()
    subject = read_token(token) if token else None
    if not subject:
        raise HTTPException(401, "Please log in again")
    return subject


def current_user(subject: str = Depends(bearer)) -> int:
    if not subject.startswith("u"):
        raise HTTPException(401, "Please log in again")
    return int(subject[1:])


def current_admin(subject: str = Depends(bearer)) -> None:
    if subject != ADMIN_SUBJECT:
        raise HTTPException(401, "Please log in again")


def rows(cur) -> list[dict]:
    out = []
    for r in cur.fetchall():
        r = dict(r)
        for k, v in r.items():
            if isinstance(v, Decimal):
                r[k] = float(v)
        if r.get("at") is not None:
            r["at"] = int(r["at"].timestamp() * 1000)
        out.append(r)
    return out


def settings(cur) -> dict:
    cur.execute("SELECT key, value FROM app_setting WHERE key IN ('qr','upi','admin_name')")
    s = {r["key"]: r["value"] for r in cur.fetchall()}
    return {"qr": s.get("qr", ""), "upi": s.get("upi", ""), "admin_name": s.get("admin_name", "Admin")}


# Same field names for the user page and the admin page.
SQL_USERS = "SELECT u.id, u.mobile AS mob, u.full_name AS name, u.email AS mail, u.balance AS bal, u.created_at AS at FROM app_user u"
SQL_DEPS = ("SELECT d.id, u.mobile AS mob, d.amount AS amt, d.utr, d.status AS st, d.created_at AS at "
            "FROM deposit d JOIN app_user u ON u.id = d.user_id")
SQL_WDS = ("SELECT w.id, u.mobile AS mob, w.amount AS amt, w.account_name AS name, w.account_number AS acc, "
           "w.bank_name AS bank, w.ifsc, w.status AS st, w.created_at AS at "
           "FROM withdrawal w JOIN app_user u ON u.id = w.user_id")
SQL_ORDERS = ("SELECT o.id, u.mobile AS mob, o.category, o.item, o.price, o.quantity AS qty, o.total, o.created_at AS at "
              "FROM purchase_order o JOIN app_user u ON u.id = o.user_id")
SQL_ADJ = ("SELECT a.id, u.mobile AS mob, a.amount AS amt, a.reason, a.created_at AS at "
           "FROM wallet_adjustment a JOIN app_user u ON u.id = a.user_id")


# ------------------------------------------------------------------ register / login

class OtpSendIn(BaseModel):
    mobile: str


def _send_sms_otp(mobile: str, code: str) -> bool:
    """Sends OTP via Fast2SMS if FAST2SMS_API_KEY is set in .env; returns True if live SMS sent."""
    api_key = os.environ.get("FAST2SMS_API_KEY", "").strip()
    if not api_key:
        return False
    try:
        params = urllib.parse.urlencode({
            "authorization": api_key,
            "route": "otp",
            "variables_values": code,
            "flash": "0",
            "numbers": mobile,
        })
        req = urllib.request.Request(f"https://www.fast2sms.com/dev/bulkV2?{params}", method="GET")
        with urllib.request.urlopen(req, timeout=8) as resp:
            return resp.status == 200
    except Exception:
        return False


@user_api.post("/api/otp/send")
def send_otp(body: OtpSendIn):
    mobile = body.mobile.strip()
    if not re.fullmatch(r"[0-9]{10}", mobile):
        raise HTTPException(400, "Enter a 10-digit mobile number")
    code = f"{random.randint(1000, 9999)}"
    with pool.connection() as conn:
        exists = conn.execute("SELECT 1 FROM app_user WHERE mobile = %s", (mobile,)).fetchone()
        if exists:
            raise HTTPException(409, "This mobile is already registered")
        conn.execute(
            """INSERT INTO otp_code (mobile, code, expires_at, verified)
               VALUES (%s, %s, now() + interval '10 minutes', FALSE)
               ON CONFLICT (mobile) DO UPDATE
               SET code = EXCLUDED.code, expires_at = EXCLUDED.expires_at, verified = FALSE""",
            (mobile, code),
        )
    sent_sms = _send_sms_otp(mobile, code)
    # In dev/local mode without SMS API key, return dev_otp so testing works out of the box.
    resp = {"ok": True, "sms_sent": sent_sms, "message": "OTP sent to your phone" if sent_sms else "OTP generated (SMS key not set)"}
    if not sent_sms:
        resp["dev_otp"] = code
    return resp


class RegisterIn(BaseModel):
    full_name: str = Field(min_length=1, max_length=100)
    mobile: str
    email: str = Field(default="", max_length=200)
    password: str = Field(min_length=4, max_length=200)


class LoginIn(BaseModel):
    mobile: str
    password: str


@user_api.post("/api/register", status_code=201)
def register(body: RegisterIn):
    mobile = body.mobile.strip()
    if not re.fullmatch(r"[0-9]{10}", mobile):
        raise HTTPException(400, "Enter a 10-digit mobile number")
    email = body.email.strip()
    if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise HTTPException(400, "Enter a valid email or leave it empty")
    try:
        with pool.connection() as conn:
            r = conn.execute(
                "INSERT INTO app_user (mobile, full_name, email, password_hash) VALUES (%s,%s,%s,%s) RETURNING id",
                (mobile, body.full_name.strip(), email, hash_password(body.password)),
            ).fetchone()
    except UniqueViolation:
        raise HTTPException(409, "This mobile is already registered")
    return {"token": make_token(f"u{r['id']}")}


@user_api.post("/api/login")
def login(body: LoginIn):
    with pool.connection() as conn:
        r = conn.execute("SELECT id, password_hash FROM app_user WHERE mobile = %s", (body.mobile.strip(),)).fetchone()
    if not r or not verify_password(body.password, r["password_hash"]):
        raise HTTPException(401, "Wrong mobile or password")
    return {"token": make_token(f"u{r['id']}")}


class AdminLoginIn(BaseModel):
    username: str
    password: str


@admin_api.post("/api/admin/login")
def admin_login(body: AdminLoginIn):
    ok_user = hmac.compare_digest(body.username.strip().encode(), ADMIN_USER.encode())
    ok_pw = hmac.compare_digest(body.password.encode(), ADMIN_PASSWORD.encode())
    if not (ok_user and ok_pw):
        raise HTTPException(401, "Wrong admin username or password")
    return {"token": make_token(ADMIN_SUBJECT)}


# ------------------------------------------------------------------ user
@user_api.get("/api/me/state")
def my_state(user_id: int = Depends(current_user)):
    with pool.connection() as conn, conn.cursor() as cur:
        cur.execute(SQL_USERS + " WHERE u.id = %s", (user_id,))
        users = rows(cur)
        if not users:
            raise HTTPException(401, "Please log in again")
        out = {"me": users[0], **settings(cur)}
        for key, sql in (("deps", SQL_DEPS), ("wds", SQL_WDS), ("orders", SQL_ORDERS), ("adj", SQL_ADJ)):
            cur.execute(sql + " WHERE u.id = %s ORDER BY 1 DESC", (user_id,))
            out[key] = rows(cur)
    return out


class DepositIn(BaseModel):
    amount: float
    utr: str = Field(min_length=4, max_length=40)


MIN_DEPOSIT = Decimal("300.00")


@user_api.post("/api/deposits", status_code=201)
def new_deposit(body: DepositIn, user_id: int = Depends(current_user)):
    amt, utr = money(body.amount), body.utr.strip()
    if amt < MIN_DEPOSIT:
        raise HTTPException(400, "Minimum deposit is ₹300")
    try:
        with pool.connection() as conn:
            conn.execute("INSERT INTO deposit (user_id, amount, utr) VALUES (%s,%s,%s)", (user_id, amt, utr))
    except UniqueViolation:
        raise HTTPException(409, "This UTR / transaction ID was already submitted")
    return {"ok": True}


class WithdrawIn(BaseModel):
    amount: float
    account_name: str = Field(min_length=1, max_length=100)
    account_number: str = Field(min_length=6, max_length=20)
    bank_name: str = Field(min_length=2, max_length=100)
    ifsc: str


@user_api.post("/api/withdrawals", status_code=201)
def new_withdrawal(body: WithdrawIn, user_id: int = Depends(current_user)):
    amt = money(body.amount)
    acc = body.account_number.strip()
    ifsc = body.ifsc.strip().upper()
    if not re.fullmatch(r"[0-9]{6,20}", acc):
        raise HTTPException(400, "Enter a valid bank account number (digits only)")
    if not re.fullmatch(r"[A-Z]{4}0[A-Z0-9]{6}", ifsc):
        raise HTTPException(400, "Enter a valid 11-character IFSC code")
    with pool.connection() as conn:
        bal = conn.execute("SELECT balance FROM app_user WHERE id = %s FOR UPDATE", (user_id,)).fetchone()["balance"]
        if bal < amt:
            raise HTTPException(400, "Amount is more than your balance")
        conn.execute("UPDATE app_user SET balance = balance - %s, updated_at = now() WHERE id = %s", (amt, user_id))
        conn.execute(
            "INSERT INTO withdrawal (user_id, amount, account_name, account_number, bank_name, ifsc) VALUES (%s,%s,%s,%s,%s,%s)",
            (user_id, amt, body.account_name.strip(), acc, body.bank_name.strip(), ifsc),
        )
    return {"ok": True}


class OrderIn(BaseModel):
    category: str = Field(min_length=1, max_length=40)
    item: str = Field(min_length=1, max_length=120)
    price: float
    quantity: int = Field(ge=1, le=1_000_000)


@user_api.post("/api/orders", status_code=201)
def new_order(body: OrderIn, user_id: int = Depends(current_user)):
    price = money(body.price, "price")
    total = price * body.quantity
    with pool.connection() as conn:
        bal = conn.execute("SELECT balance FROM app_user WHERE id = %s FOR UPDATE", (user_id,)).fetchone()["balance"]
        if bal < total:
            raise HTTPException(400, "Not enough wallet balance. Please deposit.")
        conn.execute("UPDATE app_user SET balance = balance - %s, updated_at = now() WHERE id = %s", (total, user_id))
        conn.execute(
            "INSERT INTO purchase_order (user_id, category, item, price, quantity, total) VALUES (%s,%s,%s,%s,%s,%s)",
            (user_id, body.category.strip(), body.item.strip(), price, body.quantity, total),
        )
    return {"ok": True}


# ------------------------------------------------------------------ admin
@admin_api.get("/api/admin/state", dependencies=[Depends(current_admin)])
def admin_state():
    with pool.connection() as conn, conn.cursor() as cur:
        out = settings(cur)
        for key, sql in (("users", SQL_USERS), ("deps", SQL_DEPS), ("wds", SQL_WDS), ("orders", SQL_ORDERS), ("adj", SQL_ADJ)):
            cur.execute(sql + " ORDER BY 1 DESC")
            out[key] = rows(cur)
    return out


class ReviewIn(BaseModel):
    action: Literal["approve", "reject"]


@admin_api.post("/api/admin/deposits/{deposit_id}/review", dependencies=[Depends(current_admin)])
def review_deposit(deposit_id: int, body: ReviewIn):
    with pool.connection() as conn:
        d = conn.execute("SELECT user_id, amount, status FROM deposit WHERE id = %s FOR UPDATE", (deposit_id,)).fetchone()
        if not d:
            raise HTTPException(404, "Deposit not found")
        if d["status"] != "pending":
            raise HTTPException(409, "This deposit is already handled")
        status = "done" if body.action == "approve" else "rejected"
        conn.execute("UPDATE deposit SET status = %s, reviewed_at = now() WHERE id = %s", (status, deposit_id))
        if status == "done":
            conn.execute("UPDATE app_user SET balance = balance + %s, updated_at = now() WHERE id = %s", (d["amount"], d["user_id"]))
    return {"ok": True}


@admin_api.post("/api/admin/withdrawals/{withdrawal_id}/review", dependencies=[Depends(current_admin)])
def review_withdrawal(withdrawal_id: int, body: ReviewIn):
    """approve = admin has paid it. reject = money goes back to the user's wallet."""
    with pool.connection() as conn:
        w = conn.execute("SELECT user_id, amount, status FROM withdrawal WHERE id = %s FOR UPDATE", (withdrawal_id,)).fetchone()
        if not w:
            raise HTTPException(404, "Withdrawal not found")
        if w["status"] != "pending":
            raise HTTPException(409, "This withdrawal is already handled")
        status = "done" if body.action == "approve" else "rejected"
        conn.execute("UPDATE withdrawal SET status = %s, reviewed_at = now() WHERE id = %s", (status, withdrawal_id))
        if status == "rejected":
            conn.execute("UPDATE app_user SET balance = balance + %s, updated_at = now() WHERE id = %s", (w["amount"], w["user_id"]))
    return {"ok": True}


class AdjustIn(BaseModel):
    type: Literal["add", "cut"]
    amount: float
    reason: str = Field(min_length=2, max_length=200)


@admin_api.post("/api/admin/users/{user_id}/adjust", dependencies=[Depends(current_admin)])
def adjust_wallet(user_id: int, body: AdjustIn):
    amt = money(body.amount)
    with pool.connection() as conn:
        u = conn.execute("SELECT balance FROM app_user WHERE id = %s FOR UPDATE", (user_id,)).fetchone()
        if not u:
            raise HTTPException(404, "User not found")
        if body.type == "cut" and u["balance"] < amt:
            raise HTTPException(400, f"Can't cut more than the user's balance (₹{u['balance']})")
        signed = amt if body.type == "add" else -amt
        conn.execute("UPDATE app_user SET balance = balance + %s, updated_at = now() WHERE id = %s", (signed, user_id))
        conn.execute("INSERT INTO wallet_adjustment (user_id, amount, reason) VALUES (%s,%s,%s)", (user_id, signed, body.reason.strip()))
    return {"ok": True}


class ScannerIn(BaseModel):
    qr: str = ""      # data:image/...;base64,... - empty keeps the current image
    upi: str = Field(default="", max_length=100)


@admin_api.post("/api/admin/scanner", dependencies=[Depends(current_admin)])
def set_scanner(body: ScannerIn):
    with pool.connection() as conn:
        if body.qr:
            if len(body.qr) > MAX_QR_CHARS or not re.fullmatch(r"data:image/(png|jpeg|gif|webp);base64,[A-Za-z0-9+/=]+", body.qr):
                raise HTTPException(400, "Upload a PNG, JPG, GIF or WEBP image under 3 MB")
            conn.execute("INSERT INTO app_setting (key, value) VALUES ('qr', %s) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value", (body.qr,))
        conn.execute("INSERT INTO app_setting (key, value) VALUES ('upi', %s) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value", (body.upi.strip(),))
    return {"ok": True}



class AdminProfileIn(BaseModel):
    admin_name: str = Field(min_length=1, max_length=80)


@admin_api.post("/api/admin/profile", dependencies=[Depends(current_admin)])
def set_admin_profile(body: AdminProfileIn):
    with pool.connection() as conn:
        conn.execute(
            "INSERT INTO app_setting (key, value) VALUES ('admin_name', %s) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value",
            (body.admin_name.strip(),),
        )
    return {"ok": True, "admin_name": body.admin_name.strip()}

# ------------------------------------------------------------------ the two apps
def health():
    with pool.connection() as conn:
        conn.execute("SELECT 1")
    return {"ok": True}


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS app_user (
  id            BIGSERIAL PRIMARY KEY,
  mobile        VARCHAR(10) NOT NULL UNIQUE CHECK (mobile ~ '^[0-9]{10}$'),
  full_name     TEXT        NOT NULL,
  email         TEXT        NOT NULL DEFAULT '',
  password_hash TEXT        NOT NULL,
  balance       NUMERIC(14,2) NOT NULL DEFAULT 0 CHECK (balance >= 0),
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS otp_code (
  mobile     VARCHAR(10) PRIMARY KEY,
  code       TEXT        NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  verified   BOOLEAN     NOT NULL DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS deposit (
  id          BIGSERIAL PRIMARY KEY,
  user_id     BIGINT NOT NULL REFERENCES app_user(id),
  amount      NUMERIC(14,2) NOT NULL CHECK (amount > 0),
  utr         TEXT NOT NULL UNIQUE,
  status      TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','done','rejected')),
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  reviewed_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS withdrawal (
  id             BIGSERIAL PRIMARY KEY,
  user_id        BIGINT NOT NULL REFERENCES app_user(id),
  amount         NUMERIC(14,2) NOT NULL CHECK (amount > 0),
  account_name   TEXT NOT NULL,
  account_number TEXT NOT NULL,
  bank_name      TEXT NOT NULL,
  ifsc           TEXT NOT NULL,
  status         TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','done','rejected')),
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  reviewed_at    TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS purchase_order (
  id         BIGSERIAL PRIMARY KEY,
  user_id    BIGINT NOT NULL REFERENCES app_user(id),
  category   TEXT NOT NULL,
  item       TEXT NOT NULL,
  price      NUMERIC(14,2) NOT NULL,
  quantity   INTEGER NOT NULL CHECK (quantity > 0),
  total      NUMERIC(16,2) NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS wallet_adjustment (
  id         BIGSERIAL PRIMARY KEY,
  user_id    BIGINT NOT NULL REFERENCES app_user(id),
  amount     NUMERIC(14,2) NOT NULL,
  reason     TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS app_setting (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL DEFAULT ''
);
"""


def create_tables():
    """Creates any missing tables when the app starts. Uses IF NOT EXISTS, so it never deletes data."""
    with pool.connection() as conn:
        conn.execute(SCHEMA_SQL)
    print("Tables ready")


user_api.add_api_route("/api/health", health)
admin_api.add_api_route("/api/health", health)

DEFAULT_CORS_ORIGINS = [
    "https://legendary-bienenstitch-2a38c0.netlify.app",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
    "http://localhost:9000",
    "http://127.0.0.1:9000",
]

_env_origins = [o.strip() for o in os.environ.get("CORS_ORIGINS", "").split(",") if o.strip()]
CORS_ORIGINS = list(dict.fromkeys(DEFAULT_CORS_ORIGINS + _env_origins))

STATIC = Path(__file__).parent / "static"

create_tables()  # make sure the database tables exist before the app starts

user_app = FastAPI(title="DC SARA777 - User API", version="1.0.0")
user_app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
user_app.include_router(user_api)
user_app.mount("/", StaticFiles(directory=STATIC / "user", html=True), name="user")

admin_app = FastAPI(title="DC SARA777 - Admin API", version="1.0.0")
admin_app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
admin_app.include_router(admin_api)
admin_app.mount("/", StaticFiles(directory=STATIC / "admin", html=True), name="admin")
