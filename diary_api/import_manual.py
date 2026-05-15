#!/usr/bin/env python3
"""Import manual diary entries from a simple text file.

Format:
    --- YYYY-MM-DD
    Entry text here.
    Can be multiple lines.

    --- YYYY-MM-DD
    Another entry.

If date is omitted (just ---), uses today's date.
Tags are auto-detected from content.
"""

import re
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = "data/diary.db"

_TAG_PATTERNS = {
    "approach": re.compile(r"approach|подошёл|подошел|подкат|познакомил|IOI|wrote her|написал ей", re.I),
    "date": re.compile(r"\bdate\b|\bдейт\b|свидание|ресторан|coffee.*(with her|together)|dinner", re.I),
    "relationship": re.compile(r"relationship|отношени|LTR|FWB|girlfriend|boyfriend|встречаемся|broke up", re.I),
    "sex": re.compile(r"\bsex\b|\bсекс\b|fuck|horny|intimacy|близость|интим|condom|naked", re.I),
    "mistake": re.compile(r"mistake|ошибк|should have|не надо было|lesson|shouldn't", re.I),
    "reflection": re.compile(r"паттерн|pattern|осознал|realize|терапи|therap|психолог|fear of|страх", re.I),
    "family": re.compile(r"\bfather\b|\bmother\b|\bparents?\b|\bмам[аеуы]\b|\bпап[аеуы]\b|\bродител\b", re.I),
    "loneliness": re.compile(r"lonely|одинок|alone|пустот[аеу]|emptiness|empty|скучаю|miss her", re.I),
    "ghosted": re.compile(r"ghost|flake|didn.t (answer|respond|read)|не ответил|игнор", re.I),
    "kiss": re.compile(r"kiss|целов|поцелу", re.I),
}


def detect_tags(text: str) -> str:
    found = [tag for tag, pat in _TAG_PATTERNS.items() if pat.search(text)]
    return ",".join(found) if found else "diary"


def parse_file(filepath: str) -> list[dict]:
    text = Path(filepath).read_text(encoding="utf-8")
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    entries = []
    # Split on --- with optional date
    parts = re.split(r"^---\s*([\d-]*)\s*$", text, flags=re.MULTILINE)

    # parts: ['before first ---', 'date1', 'text1', 'date2', 'text2', ...]
    i = 1  # skip content before first ---
    while i < len(parts) - 1:
        date_str = parts[i].strip() or today
        body = parts[i + 1].strip()
        i += 2

        if not body:
            continue

        try:
            date = datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            date = datetime.strptime(today, "%Y-%m-%d")

        entries.append({
            "text": body,
            "date": date,
            "tags": detect_tags(body),
            "preview": body.split("\n")[0][:80],
        })

    return entries


def import_to_db(entries: list[dict], db_path: str):
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS diary_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            voice_text TEXT NOT NULL,
            duration INTEGER DEFAULT 0,
            message_id INTEGER DEFAULT 0,
            tags TEXT DEFAULT ''
        )
    """)

    for entry in entries:
        conn.execute(
            """INSERT INTO diary_entries (user_id, created_at, voice_text, duration, message_id, tags)
               VALUES (?, ?, ?, 0, 0, ?)""",
            (0, entry["date"].isoformat(), entry["text"], entry["tags"]),
        )

    conn.commit()
    count = conn.execute("SELECT COUNT(*) FROM diary_entries").fetchone()[0]
    conn.close()
    return count


def main():
    filepath = sys.argv[1] if len(sys.argv) > 1 else "../diary/manual_entries.md"
    db_path = sys.argv[2] if len(sys.argv) > 2 else DB_PATH

    if not Path(filepath).exists():
        print(f"File not found: {filepath}")
        sys.exit(1)

    entries = parse_file(filepath)
    if not entries:
        print("No entries found. Format: --- YYYY-MM-DD followed by text.")
        sys.exit(0)

    print(f"Parsed {len(entries)} entries:")
    for i, e in enumerate(entries, 1):
        print(f"  {i}. [{e['tags']:30s}] {e['date'].strftime('%Y-%m-%d')} | {e['preview']}")

    confirm = input("\nImport? [y/N] ").strip().lower()
    if confirm != "y":
        print("Cancelled.")
        sys.exit(0)

    total = import_to_db(entries, db_path)
    print(f"Done. Total entries in DB: {total}")


if __name__ == "__main__":
    main()
