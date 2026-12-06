@echo off
where tailscale >nul 2>nul
if errorlevel 1 (
 echo Install Tailscale on both devices and sign in to the same private network.
 pause
 exit /b 1
)
echo Keep the app and this window open. Copy the HTTPS address to your other device.
echo Press Ctrl+C to stop sharing this session.
tailscale serve http://127.0.0.1:5000
pause
