-- DC SARA777 database tables. Safe to run again: it only adds what is missing.
SET client_min_messages = warning;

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

-- Money the user says they paid by scanning the QR. Added to the wallet only when the admin approves.
CREATE TABLE IF NOT EXISTS deposit (
  id          BIGSERIAL PRIMARY KEY,
  user_id     BIGINT      NOT NULL REFERENCES app_user(id),
  amount      NUMERIC(14,2) NOT NULL CHECK (amount > 0),
  utr         TEXT        NOT NULL,
  status      TEXT        NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','done','rejected')),
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  reviewed_at TIMESTAMPTZ
);
-- the same UTR can't be claimed twice (unless the earlier claim was rejected)
CREATE UNIQUE INDEX IF NOT EXISTS deposit_utr_once ON deposit (upper(utr)) WHERE status <> 'rejected';

-- Taken from the wallet when requested. 'done' = admin paid it; 'rejected' = money returned to wallet.
CREATE TABLE IF NOT EXISTS withdrawal (
  id             BIGSERIAL PRIMARY KEY,
  user_id        BIGINT      NOT NULL REFERENCES app_user(id),
  amount         NUMERIC(14,2) NOT NULL CHECK (amount > 0),
  account_name   TEXT        NOT NULL,
  account_number TEXT        NOT NULL,
  bank_name      TEXT        NOT NULL,
  ifsc           TEXT        NOT NULL CHECK (ifsc ~ '^[A-Z]{4}0[A-Z0-9]{6}$'),
  status         TEXT        NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','done','rejected')),
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  reviewed_at    TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS purchase_order (
  id         BIGSERIAL PRIMARY KEY,
  user_id    BIGINT      NOT NULL REFERENCES app_user(id),
  category   TEXT        NOT NULL,
  item       TEXT        NOT NULL,
  price      NUMERIC(14,2) NOT NULL CHECK (price > 0),
  quantity   INTEGER     NOT NULL CHECK (quantity >= 1),
  total      NUMERIC(16,2) NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Money the admin added (+) or cut (-) by hand, with a reason.
CREATE TABLE IF NOT EXISTS wallet_adjustment (
  id         BIGSERIAL PRIMARY KEY,
  user_id    BIGINT      NOT NULL REFERENCES app_user(id),
  amount     NUMERIC(14,2) NOT NULL CHECK (amount <> 0),
  reason     TEXT        NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Scanner (QR image) and UPI ID shown on the Deposit page.
CREATE TABLE IF NOT EXISTS app_setting (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS deposit_user_idx    ON deposit (user_id);
CREATE INDEX IF NOT EXISTS withdrawal_user_idx ON withdrawal (user_id);
CREATE INDEX IF NOT EXISTS order_user_idx      ON purchase_order (user_id);
CREATE INDEX IF NOT EXISTS adjust_user_idx     ON wallet_adjustment (user_id);

-- OTP verification for user registration
CREATE TABLE IF NOT EXISTS otp_code (
  mobile     VARCHAR(10) PRIMARY KEY CHECK (mobile ~ '^[0-9]{10}$'),
  code       VARCHAR(6)  NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  verified   BOOLEAN     NOT NULL DEFAULT FALSE
);
