"""
Structured data layer — SQLite database for cases, witnesses, exhibits,
trial sessions, and scores.

This is the "SQL/JSON" side of the pipeline: exact facts, exact lookups.
Use this for anything that must be precisely correct (names, dates, sections,
exhibit IDs).  Use the vector store (vector_store.py) for flexible semantic
retrieval over longer documents.
"""

import json
import sqlite3
from pathlib import Path
from typing import Optional

DB_PATH = Path(__file__).parent / "nizam.db"

# ============================================================
#  Schema
# ============================================================

_SCHEMA = """
CREATE TABLE IF NOT EXISTS cases (
    id            TEXT PRIMARY KEY,
    title         TEXT NOT NULL,
    court         TEXT,
    case_number   TEXT,
    charge_section TEXT,
    category      TEXT,         -- criminal | civil | family | constitutional | labour
    difficulty    TEXT,
    facts_summary TEXT,
    burden_of_proof TEXT DEFAULT 'beyond reasonable doubt',
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS witnesses (
    id            TEXT PRIMARY KEY,    -- e.g. pw1_doctor
    case_id       TEXT NOT NULL,
    name          TEXT NOT NULL,
    designation   TEXT,
    personality   TEXT DEFAULT 'cooperative',
    for_side      TEXT DEFAULT 'prosecution',
    knowledge_base TEXT NOT NULL,      -- the sealed knowledge the LLM receives
    FOREIGN KEY (case_id) REFERENCES cases(id)
);

CREATE TABLE IF NOT EXISTS exhibits (
    id            TEXT NOT NULL,       -- e.g. EX-1
    case_id       TEXT NOT NULL,
    name          TEXT NOT NULL,
    type          TEXT,                -- FIR | Medical | Documentary | Forensic | Contract
    date_logged   TEXT,
    content       TEXT NOT NULL,
    significance  TEXT,
    PRIMARY KEY (id, case_id),
    FOREIGN KEY (case_id) REFERENCES cases(id)
);

CREATE TABLE IF NOT EXISTS precedents (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id       TEXT NOT NULL,
    citation      TEXT NOT NULL,       -- e.g. "Naveed Asghar v. State PLD 2021 SC 600"
    principle     TEXT,                -- what the case established
    FOREIGN KEY (case_id) REFERENCES cases(id)
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_precedents_unique ON precedents (case_id, citation);

CREATE TABLE IF NOT EXISTS trial_sessions (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id       TEXT NOT NULL,
    side          TEXT NOT NULL,
    app_mode      TEXT DEFAULT 'trial',
    judge_personality TEXT DEFAULT 'neutral',
    started_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    ended_at      TIMESTAMP,
    transcript    TEXT,
    verdict_outcome TEXT,
    FOREIGN KEY (case_id) REFERENCES cases(id)
);

CREATE TABLE IF NOT EXISTS scores (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id    INTEGER NOT NULL,
    legal         INTEGER,
    precedent     INTEGER,
    persuasion    INTEGER,
    procedure_    INTEGER,
    total         INTEGER,
    grade         TEXT,
    overall       TEXT,
    coach_report  TEXT,                -- JSON blob of full CoachReport
    FOREIGN KEY (session_id) REFERENCES trial_sessions(id)
);

CREATE TABLE IF NOT EXISTS documents (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id       TEXT,
    doc_type      TEXT,               -- FIR | judgment | statute | medical | contract | other
    filename      TEXT,
    raw_text      TEXT NOT NULL,
    cleaned_text  TEXT,
    metadata_json TEXT,               -- extracted dates, names, sections as JSON
    ingested_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (case_id) REFERENCES cases(id)
);
"""


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    conn = get_db()
    conn.executescript(_SCHEMA)
    conn.commit()
    conn.close()


# ============================================================
#  Case CRUD
# ============================================================

def upsert_case(case: dict):
    conn = get_db()
    conn.execute("""
        INSERT INTO cases (id, title, court, case_number, charge_section,
                           category, difficulty, facts_summary, burden_of_proof)
        VALUES (:id, :title, :court, :case_number, :charge_section,
                :category, :difficulty, :facts_summary, :burden_of_proof)
        ON CONFLICT(id) DO UPDATE SET
            title=excluded.title, court=excluded.court,
            facts_summary=excluded.facts_summary,
            burden_of_proof=excluded.burden_of_proof
    """, case)
    conn.commit()
    conn.close()


def get_case(case_id: str) -> Optional[dict]:
    conn = get_db()
    row = conn.execute("SELECT * FROM cases WHERE id=?", (case_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


# ============================================================
#  Witness CRUD
# ============================================================

def upsert_witness(witness: dict):
    conn = get_db()
    conn.execute("""
        INSERT INTO witnesses (id, case_id, name, designation, personality,
                               for_side, knowledge_base)
        VALUES (:id, :case_id, :name, :designation, :personality,
                :for_side, :knowledge_base)
        ON CONFLICT(id) DO UPDATE SET
            name=excluded.name, designation=excluded.designation,
            personality=excluded.personality, knowledge_base=excluded.knowledge_base
    """, witness)
    conn.commit()
    conn.close()


def get_witness(witness_id: str) -> Optional[dict]:
    conn = get_db()
    row = conn.execute("SELECT * FROM witnesses WHERE id=?", (witness_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def get_witnesses_for_case(case_id: str) -> list[dict]:
    conn = get_db()
    rows = conn.execute("SELECT * FROM witnesses WHERE case_id=? ORDER BY id", (case_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ============================================================
#  Exhibit CRUD
# ============================================================

def upsert_exhibit(exhibit: dict):
    conn = get_db()
    conn.execute("""
        INSERT INTO exhibits (id, case_id, name, type, date_logged, content, significance)
        VALUES (:id, :case_id, :name, :type, :date_logged, :content, :significance)
        ON CONFLICT(id, case_id) DO UPDATE SET
            content=excluded.content, significance=excluded.significance
    """, exhibit)
    conn.commit()
    conn.close()


def get_exhibits_for_case(case_id: str) -> list[dict]:
    conn = get_db()
    rows = conn.execute("SELECT * FROM exhibits WHERE case_id=? ORDER BY id", (case_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_exhibit(exhibit_id: str, case_id: str) -> Optional[dict]:
    conn = get_db()
    row = conn.execute("SELECT * FROM exhibits WHERE id=? AND case_id=?", (exhibit_id, case_id)).fetchone()
    conn.close()
    return dict(row) if row else None


# ============================================================
#  Precedent CRUD
# ============================================================

def add_precedent(case_id: str, citation: str, principle: str = ""):
    conn = get_db()
    conn.execute(
        "INSERT OR IGNORE INTO precedents (case_id, citation, principle) VALUES (?,?,?)",
        (case_id, citation, principle),
    )
    conn.commit()
    conn.close()


def get_precedents_for_case(case_id: str) -> list[dict]:
    conn = get_db()
    rows = conn.execute("SELECT * FROM precedents WHERE case_id=? ORDER BY id", (case_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ============================================================
#  Trial session tracking
# ============================================================

def create_session(case_id: str, side: str, app_mode: str = "trial",
                   judge_personality: str = "neutral") -> int:
    conn = get_db()
    cur = conn.execute("""
        INSERT INTO trial_sessions (case_id, side, app_mode, judge_personality)
        VALUES (?, ?, ?, ?)
    """, (case_id, side, app_mode, judge_personality))
    conn.commit()
    session_id = cur.lastrowid
    conn.close()
    return session_id


def end_session(session_id: int, transcript: str, verdict_outcome: str):
    conn = get_db()
    conn.execute("""
        UPDATE trial_sessions SET ended_at=CURRENT_TIMESTAMP,
            transcript=?, verdict_outcome=? WHERE id=?
    """, (transcript, verdict_outcome, session_id))
    conn.commit()
    conn.close()


def save_score(session_id: int, score_data: dict):
    conn = get_db()
    conn.execute("""
        INSERT INTO scores (session_id, legal, precedent, persuasion, procedure_,
                           total, grade, overall, coach_report)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (session_id,
          score_data.get("legal", 0), score_data.get("precedent", 0),
          score_data.get("persuasion", 0), score_data.get("procedure", 0),
          score_data.get("total", 0), score_data.get("grade", ""),
          score_data.get("overall", ""),
          json.dumps(score_data.get("coach_report")) if score_data.get("coach_report") else None))
    conn.commit()
    conn.close()


def get_session_history(case_id: str = None, limit: int = 20) -> list[dict]:
    conn = get_db()
    if case_id:
        rows = conn.execute(
            "SELECT * FROM trial_sessions WHERE case_id=? ORDER BY started_at DESC LIMIT ?",
            (case_id, limit)).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM trial_sessions ORDER BY started_at DESC LIMIT ?",
            (limit,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ============================================================
#  Document ingestion tracking
# ============================================================

def store_document(case_id: str, doc_type: str, filename: str,
                   raw_text: str, cleaned_text: str, metadata: dict) -> int:
    conn = get_db()
    cur = conn.execute("""
        INSERT INTO documents (case_id, doc_type, filename, raw_text, cleaned_text, metadata_json)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (case_id, doc_type, filename, raw_text, cleaned_text, json.dumps(metadata)))
    conn.commit()
    doc_id = cur.lastrowid
    conn.close()
    return doc_id


def get_documents_for_case(case_id: str) -> list[dict]:
    conn = get_db()
    rows = conn.execute("SELECT * FROM documents WHERE case_id=? ORDER BY ingested_at DESC",
                        (case_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ============================================================
#  Seed Case 1 data
# ============================================================

def seed_case1():
    """Insert the hardcoded Case 1 data into the database."""
    from case_data import WITNESS_REGISTRY

    upsert_case({
        "id": "c1",
        "title": "State vs. Ahmed Khan",
        "court": "High Court of Lahore",
        "case_number": "Criminal Appeal No. 247/2026",
        "charge_section": "Section 302 PPC",
        "category": "criminal",
        "difficulty": "Advanced",
        "facts_summary": "On the night of 14 March 2025, Mr. Akbar Hussain was found dead at his residence in Model Town, Lahore. The accused Ahmed Khan — a neighbour with a 9-year property dispute — was arrested 36 hours later. No eyewitnesses. Prosecution relies on circumstantial evidence.",
        "burden_of_proof": "beyond reasonable doubt",
    })

    for wid, w in WITNESS_REGISTRY.items():
        upsert_witness({
            "id": wid,
            "case_id": "c1",
            "name": w["name"],
            "designation": w["designation"],
            "personality": w["personality"],
            "for_side": "prosecution",
            "knowledge_base": w["knowledge_base"],
        })

    exhibits = [
        {"id": "EX-1", "case_id": "c1", "name": "FIR No. 47/2025", "type": "FIR",
         "date_logged": "15 March 2025",
         "content": "FIRST INFORMATION REPORT\nFIR No. 47/2025\nPolice Station: Model Town, Lahore\nDate: 15 March 2025, 08:30 AM\n\nComplainant: Tariq Hussain (brother of deceased)\nAccused: Ahmed Khan, s/o Bashir Khan, resident of 12-B Model Town\n\nStatement: On the night of 14 March 2025, my brother Akbar Hussain was found dead. Ahmed Khan has a longstanding property dispute with my brother. I suspect him.\n\nNote: FIR registered approximately 36 hours after estimated time of death.",
         "significance": "36-hour delay raises questions about prosecution credibility"},
        {"id": "EX-2", "case_id": "c1", "name": "Post-Mortem Report", "type": "Medical",
         "date_logged": "15 March 2025",
         "content": "POST-MORTEM EXAMINATION REPORT\nDeceased: Akbar Hussain, male, approx. 55 years\nDate: 15 March 2025\nCause of death: Single blunt-force trauma to posterior cranium.\nTime of death: Between 9:00 PM and 11:00 PM on 14 March 2025.\nNo defensive wounds. No sign of struggle. Toxicology: negative.",
         "significance": "Establishes time of death window; no defensive wounds suggests surprise attack"},
        {"id": "EX-3", "case_id": "c1", "name": "CDR Records — Ahmed Khan", "type": "Documentary",
         "date_logged": "16 March 2025",
         "content": "CALL DETAIL RECORDS\nSubscriber: Ahmed Khan\nPeriod: 14 March 2025, 8:00 PM – 11:30 PM\n\n20:12 MT-07 ~1.8km from scene\n20:45 MT-07 ~1.8km\n21:03 MT-05 ~0.9km from scene\n21:17 MT-05 ~1.1km\n22:04 MT-09 Gulberg ~4.2km\n22:31 MT-09 Gulberg\n\nDevice within 2km of scene between 9:00-10:00 PM.",
         "significance": "Places phone near scene but CDR shows phone location, not person location"},
        {"id": "EX-4", "case_id": "c1", "name": "PFSA Forensic Report", "type": "Forensic",
         "date_logged": "20 March 2025",
         "content": "PUNJAB FORENSIC SCIENCE AGENCY\nReport No. FB/2025/1204\nAnalyst: Dr. Sohail Raza\n\nSample collected: 15 March 2025, 02:00 AM\nLogged into PFSA: 15 March 2025, 08:10 PM [18-hour gap]\n\nFindings: Trace fibres consistent with fibres from accused's shirt. Probability of random match: <0.1%.\n\nConclusion: Forensic evidence supports presence of accused at scene.\nNote: Chain-of-custody form attached (PFSA/CC-7).",
         "significance": "18-hour chain-of-custody gap is the key defence vulnerability"},
    ]
    for ex in exhibits:
        upsert_exhibit(ex)

    precedents = [
        ("Ghulam Qadir v. State PLD 2008 SC 66", "Circumstantial evidence must form an unbroken chain"),
        ("Naveed Asghar v. State PLD 2021 SC 600", "Each link in circumstantial chain must be proved beyond reasonable doubt"),
        ("Tariq Mehmood v. State PLD 2017 Lahore 412", "FIR delay alone does not discredit prosecution"),
        ("Muhammad Akram v. State 2019 SCMR 2014", "Forensic evidence must meet chain-of-custody requirements"),
        ("Muhammad Akhtar v. State 2021 SCMR 1834", "Benefit of doubt extends to single break in circumstantial chain"),
    ]
    for citation, principle in precedents:
        add_precedent("c1", citation, principle)


# ============================================================
#  Init on import
# ============================================================

init_db()
