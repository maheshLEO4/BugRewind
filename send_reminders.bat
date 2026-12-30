@echo off
cd /d "%~dp0"
uv run python -m app.reminders >> reminders.log 2>&1
