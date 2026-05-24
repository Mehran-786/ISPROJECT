@echo off
echo Starting Trade-Sentinel Server...
echo Please wait 2 seconds...
start cmd /k "py app.py"
timeout /t 2 /nobreak > nul
start http://127.0.0.1:5000
exit
