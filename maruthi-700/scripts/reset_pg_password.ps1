# Resets the password of the PostgreSQL "postgres" user when it has been forgotten.
# How: temporarily allow local login without a password, set the new password, then restore security.
$ErrorActionPreference = 'Stop'
Write-Host ""
Write-Host "  =========================================="
Write-Host "    Reset PostgreSQL password"
Write-Host "  =========================================="
Write-Host ""

$svc = Get-CimInstance Win32_Service | Where-Object { $_.Name -like 'postgresql*' } | Select-Object -First 1
if (-not $svc) { Write-Host "  PostgreSQL is not installed on this computer." -ForegroundColor Red; exit 1 }
$exe  = $svc.PathName -replace '^"([^"]+)".*$', '$1'
$bin  = Split-Path $exe
if ($svc.PathName -match '-D\s+"([^"]+)"') { $data = $Matches[1] } elseif ($svc.PathName -match '-D\s+(\S+)') { $data = $Matches[1] }
$hba  = Join-Path $data 'pg_hba.conf'
$psql = Join-Path $bin 'psql.exe'
Write-Host "  Found $($svc.Name)"
Write-Host "  Data folder: $data"
Write-Host ""

do {
  $p1 = Read-Host "  Choose a NEW password (letters and numbers, at least 6)"
  $p2 = Read-Host "  Type it again"
  $ok = ($p1 -eq $p2) -and ($p1.Length -ge 6) -and ($p1 -notmatch "['""\\]")
  if (-not $ok) { Write-Host "  Passwords must match, be 6+ characters and have no quotes or backslash. Try again." -ForegroundColor Yellow }
} until ($ok)

$backup = "$hba.before-reset"
Copy-Item $hba $backup -Force
try {
  Write-Host "  Step 1/3: allowing temporary local access..."
  Set-Content -Path $hba -Encoding ASCII -Value @(
    "host all all 127.0.0.1/32 trust",
    "host all all ::1/128 trust"
  )
  Restart-Service -Name $svc.Name -Force
  Start-Sleep -Seconds 3

  Write-Host "  Step 2/3: setting the new password..."
  & $psql -U postgres -h 127.0.0.1 -d postgres -q -c "ALTER USER postgres WITH PASSWORD '$p1';"
  if ($LASTEXITCODE -ne 0) { throw "Could not set the password." }
}
finally {
  Write-Host "  Step 3/3: restoring normal security..."
  Copy-Item $backup $hba -Force
  Restart-Service -Name $svc.Name -Force
  Start-Sleep -Seconds 2
}

$env:PGPASSWORD = $p1
& $psql -U postgres -h localhost -d postgres -tAc "SELECT 1" | Out-Null
if ($LASTEXITCODE -eq 0) {
  Write-Host ""
  Write-Host "  Done! The PostgreSQL password is now: $p1" -ForegroundColor Green
  Write-Host "  Write it down. Now double-click setup.bat and type this password when asked."
} else {
  Write-Host "  The password was set, but a test login failed. Send a screenshot of this window." -ForegroundColor Red
}
