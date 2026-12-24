@echo off
REM Starts Django backend and Vite frontend in separate windows (local development)
start "EPSS AA01 Backend" cmd /k "cd /d "%~dp0backend" && python manage.py runserver 0.0.0.0:8000"
start "EPSS AA01 Frontend" cmd /k "cd /d "%~dp0frontend" && npm run dev"
echo Backend: http://localhost:8000  |  Frontend: http://localhost:5173
