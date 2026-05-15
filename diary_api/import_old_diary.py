#!/usr/bin/env python3
"""Import old_diary.md — free-form diary with paragraphs separated by blank lines.

Groups consecutive non-empty paragraphs into entries, splitting on 2+ blank lines.
Detects dates from text (Март 2024, 25е июня, 13.05.2025, etc.)
"""

import re
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

DB_PATH = "data/diary.db"

_TAG_PATTERNS = {
    "approach": re.compile(r"approach|подошёл|подошел|подкат|познакомил|IOI|wrote her|написал ей|тиндер|tinder", re.I),
    "date": re.compile(r"\bdate\b|\bдейт\b|свидание|ресторан|coffee.*(with her|together)|dinner|свидани", re.I),
    "relationship": re.compile(r"relationship|отношени|LTR|FWB|girlfriend|boyfriend|встречаемся|broke up|расстал", re.I),
    "sex": re.compile(r"\bsex\b|\bсекс\b|fuck|horny|intimacy|близость|интим|condom|naked|секстинг|нюдс", re.I),
    "mistake": re.compile(r"mistake|ошибк|should have|не надо было|lesson|shouldn't|зря", re.I),
    "reflection": re.compile(r"паттерн|pattern|осознал|realize|терапи|therap|психолог|fear of|страх|одиночеств", re.I),
    "family": re.compile(r"\bfather\b|\bmother\b|\bparents?\b|\bмам[аеуы]\b|\bпап[аеуы]\b|\bродител\b", re.I),
    "loneliness": re.compile(r"lonely|одинок|alone|один\b|пустот[аеу]|emptiness|empty|скучаю|miss her|одиночеств", re.I),
    "running": re.compile(r"\bбег\b|running|\brun\b|забег|марафон|трейл|trail|пробежк", re.I),
}

_RU_MONTHS = {
    "январ": 1, "феврал": 2, "март": 3, "апрел": 4, "мая": 5, "май": 5,
    "июн": 6, "июл": 7, "август": 8, "сентябр": 9, "октябр": 10,
    "ноябр": 11, "декабр": 12,
}

_EN_MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
}


def _extract_date(text: str, prev_date: datetime) -> datetime:
    """Try to find a date in text. Falls back to prev_date."""
    # DD.MM.YYYY or DD/MM/YYYY
    m = re.search(r"(\d{1,2})[./](\d{1,2})[./](20\d{2})", text)
    if m:
        try:
            return datetime(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        except ValueError:
            pass

    # "25е июня" or "Март 2024" or "Февраль 2024"
    for prefix, month_num in _RU_MONTHS.items():
        m = re.search(rf"{prefix}\w*\s*(20\d{{2}})", text, re.I)
        if m:
            return datetime(int(m.group(1)), month_num, 1)
        # "25е июня" (no year)
        m = re.search(rf"(\d{{1,2}})\s*[её]?\s*{prefix}", text, re.I)
        if m:
            return datetime(prev_date.year, month_num, int(m.group(1)))

    # English: "June 2024", "March 2024"
    for prefix, month_num in _EN_MONTHS.items():
        m = re.search(rf"{prefix}\w*\s*(20\d{{2}})", text, re.I)
        if m:
            return datetime(int(m.group(1)), month_num, 1)

    return prev_date


def _detect_tags(text: str) -> str:
    found = [tag for tag, pat in _TAG_PATTERNS.items() if pat.search(text)]
    return ",".join(found) if found else "diary"


def parse_file(filepath: str) -> list[dict]:
    text = Path(filepath).read_text(encoding="utf-8")

    # Split on double blank lines (single paragraph = one entry)
    blocks = re.split(r"\n\s*\n", text)

    entries = []
    current_date = datetime(2023, 9, 1)  # Starting estimate

    for block in blocks:
        body = block.strip()
        if not body or len(body) < 30:
            continue

        current_date = _extract_date(body, current_date)

        entries.append({
            "text": body,
            "date": current_date,
            "tags": _detect_tags(body),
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
    filepath = sys.argv[1] if len(sys.argv) > 1 else "../diary/old_diary.md"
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
