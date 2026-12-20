-- Wipe all users, deposits, withdrawals, orders, wallet adjustments, and OTP codes.
-- Keeps app_setting (QR, UPI, admin_name) intact.
TRUNCATE TABLE
  purchase_order,
  wallet_adjustment,
  deposit,
  withdrawal,
  otp_code,
  app_user
RESTART IDENTITY CASCADE;
