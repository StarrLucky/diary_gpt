#!/usr/bin/env python3
"""Import voice_diary.md into diary SQLite database.

Format: entries separated by #### lines, plain text (no structured headers).
"""

import re
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

DB_PATH = "data/diary.db"

# Date patterns
_DATE_DMY = re.compile(r"(\d{1,2})[./](\d{1,2})[./](20\d{2})")
_DATE_YMD = re.compile(r"(20\d{2})[.-](\d{1,2})[.-](\d{1,2})")
_DATE_TEXT = re.compile(
    r"(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2}),?\s*(20\d{2})",
    re.IGNORECASE,
)
_DATE_RU_MONTHS = {
    "январ": 1, "феврал": 2, "март": 3, "апрел": 4, "мая": 5, "май": 5,
    "июн": 6, "июл": 7, "август": 8, "сентябр": 9, "октябр": 10,
    "ноябр": 11, "декабр": 12,
}

# Tag detection
_TAG_PATTERNS = {
    "approach": re.compile(
        r"approach|opener|compliment|подошёл|подошел|подкат|познакомил|IOI|open(ed|ing)|struck up|said hi|wrote her|написал ей",
        re.IGNORECASE,
    ),
    "date": re.compile(
        r"\bdate\b|\bдейт\b|свидание|ресторан|coffee.*(with her|together)|dinner|went.*(to her|to his)|пошли к (ней|нему)|had.*(wine|dinner|breakfast).*(with|together)",
        re.IGNORECASE,
    ),
    "relationship": re.compile(
        r"relationship|отношени|LTR|FWB|girlfriend|boyfriend|партн[её]р|бросил|расстал|broke up|together for|friends with benefits|встречаемся",
        re.IGNORECASE,
    ),
    "sex": re.compile(
        r"\bsex\b|\bсекс\b|laid|fuck|кончил|оргазм|LMR|escalat|horny|condom|naked|intimacy|близость|интим",
        re.IGNORECASE,
    ),
    "mistake": re.compile(
        r"mistake|ошибк|should have|не надо было|lesson|урок|shouldn't|не стоило|fucked.?up|облажал",
        re.IGNORECASE,
    ),
    "reflection": re.compile(
        r"паттерн|pattern|осознал|realize|самообман|self-deception|защитный механизм|fear of|страх|избега|avoid|терапи|therap|psycholog|психолог",
        re.IGNORECASE,
    ),
    "family": re.compile(
        r"\bfather\b|\bmother\b|\bparents?\b|\bмам[аеуы]\b|\bпап[аеуы]\b|\bродител\b|\bсемь[яеи]\b",
        re.IGNORECASE,
    ),
    "loneliness": re.compile(
        r"lonely|одинок|alone|один$|пустот[аеу]|emptiness|empty|скучаю|miss her|miss him",
        re.IGNORECASE,
    ),
    "ghosted": re.compile(
        r"ghost|flake|didn.t (answer|respond|read)|не ответил|не прочитал|игнор|ignored",
        re.IGNORECASE,
    ),
    "kiss": re.compile(r"kiss|целов|поцелу", re.IGNORECASE),
}


def _extract_date(text: str) -> datetime:
    """Try to extract date from text."""
    # DD.MM.YYYY
    m = _DATE_DMY.search(text)
    if m:
        try:
            return datetime(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        except ValueError:
            pass

    # YYYY-MM-DD
    m = _DATE_YMD.search(text)
    if m:
        try:
            return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            pass

    # "June 11, 2025"
    m = _DATE_TEXT.search(text)
    if m:
        month_names = {
            "january": 1, "february": 2, "march": 3, "april": 4,
            "may": 5, "june": 6, "july": 7, "august": 8,
            "september": 9, "october": 10, "november": 11, "december": 12,
        }
        month_str = m.group(0).split()[0].lower()
        month = month_names.get(month_str, 1)
        try:
            return datetime(int(m.group(2)), month, int(m.group(1)))
        except ValueError:
            pass

    return datetime(2025, 1, 1)  # Default for voice diary entries


def _detect_tags(text: str) -> str:
    """Detect tags from content."""
    found = []
    for tag, pattern in _TAG_PATTERNS.items():
        if pattern.search(text):
            found.append(tag)
    if not found:
        found.append("diary")
    return ",".join(found)


def parse_file(filepath: str) -> list[dict]:
    """Parse voice_diary.md: split on #### separators."""
    text = Path(filepath).read_text(encoding="utf-8")

    # Split on #### lines
    raw_entries = re.split(r"\n####\n?", text)

    entries = []
    for raw in raw_entries:
        body = raw.strip()
        if not body or len(body) < 20:  # Skip empty/tiny fragments
            continue

        # First line as preview for logging
        first_line = body.split("\n")[0][:80]

        entries.append({
            "text": body,
            "date": _extract_date(body),
            "tags": _detect_tags(body),
            "preview": first_line,
        })

    return entries


def import_to_db(entries: list[dict], db_path: str):
    """Insert entries into SQLite."""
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
    filepath = sys.argv[1] if len(sys.argv) > 1 else "../diary/voice_diary.md"
    db_path = sys.argv[2] if len(sys.argv) > 2 else DB_PATH

    if not Path(filepath).exists():
        print(f"File not found: {filepath}")
        sys.exit(1)

    entries = parse_file(filepath)
    print(f"Parsed {len(entries)} entries:")
    for i, e in enumerate(entries, 1):
        print(f"  {i:3d}. [{e['tags']:40s}] {e['date'].strftime('%Y-%m-%d')} | {e['preview']}")

    print(f"\nImporting to {db_path}...")
    total = import_to_db(entries, db_path)
    print(f"Done. Total entries in DB: {total}")


if __name__ == "__main__":
    main()
