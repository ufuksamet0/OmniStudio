"""Atomic daily outbound request cap; stores counts only, never prompts or keys."""
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


def reserve():
    from .ai_client import AIError
    limit=int(os.getenv('AI_DAILY_REQUEST_LIMIT','1000'))
    if limit<1:raise AIError('Outbound AI requests are disabled by the installation limit')
    directory=Path(os.getenv('DATA_DIR','.data'));directory.mkdir(parents=True,exist_ok=True)
    path=directory/'ai-usage.sqlite3'
    day=datetime.now(timezone.utc).strftime('%Y-%m-%d')
    try:
        with sqlite3.connect(str(path),timeout=15) as connection:
            connection.execute('CREATE TABLE IF NOT EXISTS usage(day TEXT PRIMARY KEY, requests INTEGER NOT NULL)')
            connection.execute('BEGIN IMMEDIATE')
            row=connection.execute('SELECT requests FROM usage WHERE day=?',(day,)).fetchone()
            if row and row[0]>=limit:raise AIError('Daily AI request limit reached; update AI_DAILY_REQUEST_LIMIT or wait for the next UTC day')
            connection.execute('INSERT INTO usage VALUES(?,1) ON CONFLICT(day) DO UPDATE SET requests=requests+1',(day,))
        path.chmod(0o600)
    except sqlite3.Error:
        raise AIError('AI usage ledger unavailable; request was not sent') from None
