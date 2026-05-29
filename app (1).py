from datetime import datetime, timedelta, time
import hashlib
import hmac
from html import escape
from pathlib import Path
import re
import secrets
import sqlite3
from uuid import uuid4

import streamlit as st


try:
    from heap_module import get_priority_queue, get_next_patient
except Exception:
    def get_priority_queue(patients):
        return sorted(patients, key=lambda item: item["priority"], reverse=True)

    def get_next_patient(patients):
        active = [patient for patient in patients if patient["status"] != "Discharged"]
        return max(active, key=lambda item: item["priority"], default=None)


st.set_page_config(
    page_title="ALGO-MED | Triage Command",
    page_icon=":hospital:",
    layout="wide",
    initial_sidebar_state="expanded",
)


DATABASE_PATH = Path(__file__).with_name("algo_med.db")
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
APP_VERSION = "2.01"

DEFAULT_DOCTORS = [
    {
        "name": "Dr. Sahil Prajapati",
        "email": "sahil.gynecology@algomed.local",
        "specialty": "Gynecology",
        "shift_start": "08:30",
        "shift_end": "16:30",
        "slot_minutes": 20,
    },
    {
        "name": "Dr. Meera Joshi",
        "email": "general@algomed.local",
        "specialty": "General Physician",
        "shift_start": "09:00",
        "shift_end": "17:00",
        "slot_minutes": 20,
    },
    {
        "name": "Dr. Arjun Mehra",
        "email": "cardiology@algomed.local",
        "specialty": "Cardiology",
        "shift_start": "10:00",
        "shift_end": "15:00",
        "slot_minutes": 25,
    },
    {
        "name": "Dr. Tara Shah",
        "email": "trauma@algomed.local",
        "specialty": "Trauma",
        "shift_start": "09:30",
        "shift_end": "14:30",
        "slot_minutes": 20,
    },
    {
        "name": "Dr. Neel Rao",
        "email": "pediatrics@algomed.local",
        "specialty": "Pediatrics",
        "shift_start": "11:00",
        "shift_end": "16:00",
        "slot_minutes": 20,
    },
]


def inject_styles():
    st.markdown(
        """
        <style>
            :root {
                --bg: #eef7f6;
                --panel: #ffffff;
                --panel-soft: #e6f4f1;
                --ink: #111827;
                --muted: #5f6b7a;
                --line: #cfdee4;
                --brand: #0a7a78;
                --brand-dark: #064b55;
                --brand-soft: #d7f0eb;
                --gold: #b7791f;
                --navy: #10243f;
                --critical: #b42318;
                --emergent: #c2410c;
                --urgent: #b7791f;
                --routine: #287d3c;
                --shadow: 0 20px 48px rgba(15, 23, 42, .08);
            }

            .stApp {
                background:
                    radial-gradient(circle at 18% 12%, rgba(52, 211, 153, .16), transparent 30%),
                    radial-gradient(circle at 86% 8%, rgba(56, 189, 248, .18), transparent 28%),
                    linear-gradient(135deg, #f5fbfa 0%, #edf7f6 42%, #f7f3ea 100%);
                color: var(--ink);
                font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
            }

            [data-testid="stHeader"] {
                background: rgba(245, 251, 250, .92);
                border-bottom: 1px solid rgba(215, 224, 232, .72);
                backdrop-filter: blur(10px);
            }

            [data-testid="stToolbar"] {
                right: 1rem;
            }

            [data-testid="stSidebar"] {
                background:
                    linear-gradient(180deg, #dbeeea 0%, #e8f3f0 48%, #eef2ed 100%);
                border-right: 1px solid #9fb8b5;
                box-shadow: 16px 0 42px rgba(15, 65, 74, .08);
            }

            [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
            [data-testid="stSidebar"] label {
                color: var(--ink);
            }

            [data-testid="stSidebar"] [data-testid="stForm"] {
                background: rgba(255,255,255,.55);
                border: 1px solid rgba(100, 125, 130, .35);
                border-radius: 14px;
                padding: 1rem;
                box-shadow: 0 14px 32px rgba(15, 65, 74, .08);
            }

            [data-testid="stSidebar"] div[data-testid="stTextInput"] input,
            [data-testid="stSidebar"] div[data-testid="stNumberInput"] input,
            [data-testid="stSidebar"] div[data-testid="stTextArea"] textarea,
            [data-testid="stSidebar"] div[data-baseweb="select"] > div {
                background: rgba(255,255,255,.92);
                border-color: #aec2c3;
            }

            [data-testid="stSidebar"] [data-testid="stSlider"] div[role="slider"] {
                background-color: #057f78;
                border-color: #057f78;
            }

            .block-container {
                padding-top: 4.25rem !important;
                padding-bottom: 2.5rem !important;
                max-width: 1380px;
            }

            h1, h2, h3 {
                letter-spacing: 0;
                color: var(--ink);
            }

            label,
            [data-testid="stMarkdownContainer"] p,
            [data-testid="stCaptionContainer"] {
                color: var(--ink);
            }

            div[data-testid="stTextInput"] input,
            div[data-testid="stNumberInput"] input,
            div[data-testid="stTextArea"] textarea,
            div[data-baseweb="select"] > div {
                background: #ffffff;
                border: 1px solid #cbd6df;
                border-radius: 8px;
                color: var(--ink);
                box-shadow: 0 1px 0 rgba(15, 23, 42, .03);
            }

            div[data-testid="stTextInput"] input:focus,
            div[data-testid="stNumberInput"] input:focus,
            div[data-testid="stTextArea"] textarea:focus {
                border-color: var(--brand);
                box-shadow: 0 0 0 3px rgba(8, 117, 111, .14);
            }

            div[data-testid="stTabs"] button {
                color: var(--muted);
                font-weight: 760;
            }

            div[data-testid="stTabs"] button[aria-selected="true"] {
                color: var(--brand-dark);
            }

            div[data-testid="stButton"] > button,
            div[data-testid="stFormSubmitButton"] > button {
                border-radius: 8px;
                border: 1px solid var(--brand);
                background: linear-gradient(180deg, #0c827b, #06635f);
                color: #ffffff;
                font-weight: 760;
                min-height: 2.55rem;
                box-shadow: 0 10px 18px rgba(8, 117, 111, .18);
            }

            div[data-testid="stButton"] > button[kind="secondary"] {
                background: #ffffff;
                color: var(--brand-dark);
                border-color: var(--line);
            }

            div[data-testid="stButton"] > button:hover,
            div[data-testid="stFormSubmitButton"] > button:hover {
                border-color: var(--brand-dark);
                background: linear-gradient(180deg, #08756f, #064e4a);
                color: #ffffff;
            }

            .app-header {
                display: flex;
                align-items: center;
                justify-content: space-between;
                gap: 1rem;
                padding: 1.15rem 1.25rem;
                border: 1px solid rgba(8, 117, 111, .16);
                background:
                    linear-gradient(120deg, rgba(255,255,255,.98), rgba(223,242,238,.95)),
                    var(--panel);
                border-radius: 10px;
                margin-bottom: 1rem;
                box-shadow: var(--shadow);
            }

            .brand-lockup {
                display: flex;
                align-items: center;
                gap: .85rem;
            }

            .brand-mark {
                position: relative;
                width: 48px;
                height: 48px;
                border-radius: 10px;
                background: linear-gradient(135deg, #064e4a, #0a8f84);
                overflow: hidden;
                box-shadow: 0 12px 20px rgba(8, 117, 111, .24);
            }

            .brand-mark::before,
            .login-mark::before {
                content: "";
                position: absolute;
                left: 50%;
                top: 50%;
                width: 42%;
                height: 42%;
                transform: translate(-50%, -50%);
                background:
                    linear-gradient(#ffffff, #ffffff) center / 100% 30% no-repeat,
                    linear-gradient(#ffffff, #ffffff) center / 30% 100% no-repeat;
                border-radius: 3px;
            }

            .brand-mark::after,
            .login-mark::after {
                content: "";
                position: absolute;
                left: 18%;
                right: 18%;
                bottom: 17%;
                height: 2px;
                background: rgba(255,255,255,.72);
                box-shadow:
                    8px -7px 0 rgba(255,255,255,.72),
                    16px 0 0 rgba(255,255,255,.72),
                    24px -7px 0 rgba(255,255,255,.72);
            }

            .header-actions {
                display: flex;
                align-items: flex-end;
                flex-direction: column;
                gap: .28rem;
            }

            .live-pill {
                display: inline-flex;
                align-items: center;
                gap: .45rem;
                border: 1px solid rgba(18, 108, 112, .18);
                background: #ffffff;
                border-radius: 999px;
                padding: .34rem .62rem;
                color: var(--brand-dark);
                font-size: .8rem;
                font-weight: 800;
            }

            .live-dot {
                width: 8px;
                height: 8px;
                border-radius: 999px;
                background: #20a56d;
                box-shadow: 0 0 0 4px rgba(32, 165, 109, .12);
            }

            .eyebrow {
                color: var(--brand-dark);
                font-size: .78rem;
                font-weight: 800;
                letter-spacing: .07em;
                text-transform: uppercase;
                margin-bottom: .12rem;
            }

            .headline {
                font-size: clamp(1.55rem, 2vw, 2rem);
                line-height: 1.1;
                font-weight: 800;
                margin: 0;
            }

            .subtle {
                color: var(--muted);
                font-size: .94rem;
            }

            .panel {
                border: 1px solid var(--line);
                background: var(--panel);
                border-radius: 10px;
                padding: 1.05rem;
                min-height: 100%;
                box-shadow: 0 12px 30px rgba(23, 32, 42, .045);
            }

            .section-head {
                display: flex;
                justify-content: space-between;
                gap: 1rem;
                align-items: flex-end;
                margin: .35rem 0 .75rem;
            }

            .section-title {
                color: var(--ink);
                font-size: 1.05rem;
                font-weight: 850;
                margin: 0;
            }

            .metric {
                border: 1px solid var(--line);
                background:
                    linear-gradient(180deg, rgba(255,255,255,.98), rgba(250,253,252,.96));
                border-radius: 10px;
                padding: 1rem 1.05rem;
                min-height: 102px;
                box-shadow: 0 12px 28px rgba(23, 32, 42, .055);
            }

            .metric-label {
                color: var(--muted);
                font-size: .78rem;
                font-weight: 760;
                text-transform: uppercase;
                letter-spacing: .06em;
            }

            .metric-value {
                color: var(--ink);
                font-size: 1.9rem;
                line-height: 1;
                font-weight: 850;
                margin-top: .45rem;
            }

            .metric-note {
                color: var(--muted);
                font-size: .86rem;
                margin-top: .38rem;
            }

            .patient-card {
                border: 1px solid rgba(217, 225, 234, .95);
                background:
                    linear-gradient(180deg, rgba(255,255,255,.99), rgba(249,253,252,.96));
                border-radius: 10px;
                padding: 1.05rem;
                margin-bottom: .82rem;
                box-shadow: 0 14px 32px rgba(15, 23, 42, .06);
            }

            .patient-row {
                display: flex;
                justify-content: space-between;
                align-items: flex-start;
                gap: .85rem;
            }

            .patient-name {
                font-weight: 800;
                font-size: 1.05rem;
                color: var(--ink);
                margin-bottom: .15rem;
            }

            .patient-meta {
                color: var(--muted);
                font-size: .9rem;
            }

            .badge {
                display: inline-flex;
                align-items: center;
                justify-content: center;
                min-width: 86px;
                border-radius: 999px;
                padding: .26rem .58rem;
                color: #ffffff;
                font-size: .78rem;
                font-weight: 800;
                white-space: nowrap;
            }

            .status-chip {
                display: inline-flex;
                border: 1px solid var(--line);
                border-radius: 999px;
                padding: .23rem .54rem;
                color: var(--ink);
                background: #fff;
                font-size: .76rem;
                font-weight: 780;
                white-space: nowrap;
            }

            .vitals {
                display: grid;
                grid-template-columns: repeat(4, minmax(0, 1fr));
                gap: .55rem;
                margin-top: .8rem;
            }

            .vital {
                border: 1px solid var(--line);
                border-radius: 8px;
                padding: .52rem .6rem;
                background: #fbfcfd;
            }

            .vital span {
                display: block;
                color: var(--muted);
                font-size: .72rem;
                font-weight: 750;
                text-transform: uppercase;
                letter-spacing: .05em;
            }

            .vital strong {
                display: block;
                color: var(--ink);
                font-size: 1rem;
                margin-top: .18rem;
            }

            .recommendation {
                border-left: 4px solid var(--brand);
                background: var(--panel-soft);
                border-radius: 8px;
                padding: .75rem .85rem;
                color: var(--ink);
                margin-top: .8rem;
            }

            .kpi-grid {
                display: grid;
                grid-template-columns: repeat(2, minmax(0, 1fr));
                gap: .65rem;
                margin-top: .75rem;
            }

            .kpi-tile {
                border: 1px solid var(--line);
                background: #ffffff;
                border-radius: 10px;
                padding: .78rem;
            }

            .kpi-tile span {
                display: block;
                color: var(--muted);
                font-size: .74rem;
                font-weight: 800;
                text-transform: uppercase;
                letter-spacing: .05em;
            }

            .kpi-tile strong {
                display: block;
                color: var(--ink);
                font-size: 1.18rem;
                margin-top: .2rem;
            }

            .acuity-row {
                display: grid;
                grid-template-columns: 92px minmax(0, 1fr) 32px;
                align-items: center;
                gap: .65rem;
                margin: .7rem 0;
                color: var(--ink);
                font-size: .9rem;
            }

            .bar-shell {
                height: 9px;
                border-radius: 999px;
                background: #edf2f6;
                overflow: hidden;
            }

            .bar-fill {
                height: 100%;
                border-radius: 999px;
            }

            .insight-list {
                display: grid;
                gap: .62rem;
                margin-top: .75rem;
            }

            .insight {
                border: 1px solid var(--line);
                border-left: 4px solid var(--brand);
                background: #ffffff;
                border-radius: 8px;
                padding: .72rem .82rem;
                color: var(--ink);
            }

            .empty-state {
                border: 1px dashed #b9c6d3;
                background: #ffffff;
                border-radius: 10px;
                padding: 1.4rem;
                color: var(--muted);
            }

            .login-shell {
                min-height: calc(100vh - 5rem);
                display: grid;
                grid-template-columns: minmax(0, 1.04fr) minmax(380px, .72fr);
                gap: 1.2rem;
                align-items: stretch;
            }

            .login-visual {
                border-radius: 14px;
                overflow: hidden;
                border: 1px solid rgba(8, 117, 111, .16);
                background:
                    radial-gradient(circle at 88% 16%, rgba(14, 165, 233, .16), transparent 28%),
                    radial-gradient(circle at 14% 82%, rgba(20, 184, 166, .16), transparent 30%),
                    linear-gradient(135deg, #ffffff 0%, #e8f7f4 58%, #fff8ed 100%);
                min-height: 590px;
                display: flex;
                align-items: center;
                padding: 2.2rem;
                color: var(--ink);
                box-shadow: 0 22px 48px rgba(15, 23, 42, .08);
            }

            .login-mark {
                position: relative;
                width: 64px;
                height: 64px;
                border-radius: 16px;
                background: linear-gradient(135deg, #064e4a, #0a8f84);
                margin-bottom: 1.2rem;
                overflow: hidden;
                box-shadow: 0 18px 30px rgba(8, 117, 111, .24);
            }

            .login-visual h1 {
                color: var(--ink);
                font-size: clamp(2.2rem, 4.5vw, 4rem);
                line-height: 1;
                margin: .42rem 0 .7rem 0;
                max-width: 760px;
            }

            .login-visual p {
                color: #334155;
                max-width: 650px;
                font-size: 1.06rem;
                line-height: 1.65;
            }

            .hero-stat-row {
                display: flex;
                gap: .65rem;
                flex-wrap: wrap;
                margin-top: 1.3rem;
            }

            .hero-stat {
                border: 1px solid var(--line);
                background: rgba(255,255,255,.88);
                border-radius: 10px;
                padding: .72rem .85rem;
                min-width: 128px;
                box-shadow: 0 10px 22px rgba(15, 23, 42, .045);
            }

            .hero-stat span {
                display: block;
                color: var(--brand-dark);
                font-size: .72rem;
                font-weight: 850;
                letter-spacing: .06em;
                text-transform: uppercase;
            }

            .hero-stat strong {
                display: block;
                color: var(--ink);
                font-size: 1.18rem;
                margin-top: .18rem;
            }

            .login-panel {
                border: 1px solid rgba(215, 224, 232, .95);
                background: #ffffff;
                border-radius: 14px;
                padding: 1.4rem;
                box-shadow: 0 24px 60px rgba(15, 23, 42, .1);
            }

            [data-testid="stVerticalBlockBorderWrapper"] {
                border-radius: 14px;
                border-color: rgba(215, 224, 232, .95);
                background: #ffffff;
                box-shadow: 0 24px 60px rgba(15, 23, 42, .1);
                margin-top: .25rem;
            }

            .auth-heading {
                border: 1px solid var(--line);
                background:
                    linear-gradient(135deg, #ffffff, #e8f7f4 72%, #fff8ed);
                border-radius: 12px;
                padding: 1rem;
                margin-bottom: 1rem;
            }

            .auth-heading h2 {
                color: var(--ink);
                font-size: 1.45rem;
                margin: .25rem 0 .28rem;
            }

            .auth-heading p {
                color: #334155;
                margin: 0;
                line-height: 1.55;
            }

            @media (max-width: 900px) {
                .block-container {
                    padding-top: 3.25rem !important;
                }

                .login-shell {
                    grid-template-columns: 1fr;
                }

                .login-visual {
                    min-height: 360px;
                }

                .app-header,
                .patient-row {
                    flex-direction: column;
                    align-items: flex-start;
                }

                .vitals {
                    grid-template-columns: repeat(2, minmax(0, 1fr));
                }

                .kpi-grid {
                    grid-template-columns: 1fr;
                }

                .section-head,
                .header-actions {
                    align-items: flex-start;
                }
            }
        </style>
        """,
        unsafe_allow_html=True,
    )


def get_db_connection():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        120_000,
    ).hex()
    return f"{salt}${digest}"


def verify_password(password, stored_hash):
    try:
        salt, expected_digest = stored_hash.split("$", 1)
    except ValueError:
        return False
    candidate_digest = hash_password(password, salt).split("$", 1)[1]
    return hmac.compare_digest(candidate_digest, expected_digest)


def table_columns(connection, table_name):
    return {
        row["name"]
        for row in connection.execute(f"PRAGMA table_info({table_name})").fetchall()
    }


def ensure_column(connection, table_name, column_name, definition):
    if column_name not in table_columns(connection, table_name):
        connection.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {definition}")


def initialize_database():
    with get_db_connection() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'admin',
                doctor_id TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS patients (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                age INTEGER NOT NULL,
                sex TEXT NOT NULL,
                department TEXT NOT NULL,
                symptoms TEXT NOT NULL,
                hr INTEGER NOT NULL,
                bp INTEGER NOT NULL,
                oxygen INTEGER NOT NULL,
                temp REAL NOT NULL,
                pain INTEGER NOT NULL,
                priority INTEGER NOT NULL,
                acuity TEXT NOT NULL,
                sla TEXT NOT NULL,
                next_action TEXT NOT NULL,
                care_lane TEXT NOT NULL,
                status TEXT NOT NULL,
                assigned_doctor_id TEXT,
                assigned_doctor_name TEXT,
                appointment_slot TEXT,
                assignment_reason TEXT,
                arrival TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS doctors (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                specialty TEXT NOT NULL,
                shift_start TEXT NOT NULL,
                shift_end TEXT NOT NULL,
                slot_minutes INTEGER NOT NULL,
                is_available INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            )
            """
        )
        ensure_column(connection, "users", "role", "TEXT NOT NULL DEFAULT 'admin'")
        ensure_column(connection, "users", "doctor_id", "TEXT")
        ensure_column(connection, "patients", "assigned_doctor_id", "TEXT")
        ensure_column(connection, "patients", "assigned_doctor_name", "TEXT")
        ensure_column(connection, "patients", "appointment_slot", "TEXT")
        ensure_column(connection, "patients", "assignment_reason", "TEXT")
        connection.execute(
            "UPDATE users SET role = 'admin' WHERE role IS NULL OR role = ''"
        )
        admin = connection.execute(
            "SELECT id FROM users WHERE email = ?",
            ("admin@algomed.local",),
        ).fetchone()
        if not admin:
            connection.execute(
                """
                INSERT INTO users (id, name, email, password_hash, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    str(uuid4()),
                    "Admin",
                    "admin@algomed.local",
                    hash_password("admin123"),
                    datetime.now().isoformat(timespec="seconds"),
                ),
            )
        seed_default_doctors(connection)


def seed_default_doctors(connection):
    for doctor in DEFAULT_DOCTORS:
        existing_doctor = connection.execute(
            "SELECT id FROM doctors WHERE email = ?",
            (doctor["email"],),
        ).fetchone()
        if existing_doctor:
            doctor_id = existing_doctor["id"]
            connection.execute(
                """
                UPDATE doctors
                SET name = ?, specialty = ?, shift_start = ?, shift_end = ?,
                    slot_minutes = ?, is_available = 1
                WHERE id = ?
                """,
                (
                    doctor["name"],
                    doctor["specialty"],
                    doctor["shift_start"],
                    doctor["shift_end"],
                    doctor["slot_minutes"],
                    doctor_id,
                ),
            )
        else:
            doctor_id = str(uuid4())
            connection.execute(
                """
                INSERT INTO doctors (
                    id, name, email, specialty, shift_start, shift_end,
                    slot_minutes, is_available, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (
                    doctor_id,
                    doctor["name"],
                    doctor["email"],
                    doctor["specialty"],
                    doctor["shift_start"],
                    doctor["shift_end"],
                    doctor["slot_minutes"],
                    datetime.now().isoformat(timespec="seconds"),
                ),
            )



def get_user_by_email(email):
    with get_db_connection() as connection:
        return connection.execute(
            "SELECT * FROM users WHERE email = ?",
            (email.lower().strip(),),
        ).fetchone()


def create_user(name, email, password):
    with get_db_connection() as connection:
        connection.execute(
            """
            INSERT INTO users (id, name, email, password_hash, role, created_at)
            VALUES (?, ?, ?, ?, 'admin', ?)
            """,
            (
                str(uuid4()),
                name.strip(),
                email.lower().strip(),
                hash_password(password),
                datetime.now().isoformat(timespec="seconds"),
            ),
        )


def update_user_password(email, password):
    with get_db_connection() as connection:
        connection.execute(
            "UPDATE users SET password_hash = ? WHERE email = ?",
            (hash_password(password), email.lower().strip()),
        )


def load_patients_from_database():
    with get_db_connection() as connection:
        rows = connection.execute(
            "SELECT * FROM patients ORDER BY priority DESC, created_at ASC"
        ).fetchall()
    return [dict(row) for row in rows]


def load_doctors_from_database(active_only=False):
    query = "SELECT * FROM doctors"
    params = ()
    if active_only:
        query += " WHERE is_available = 1"
    query += " ORDER BY CASE WHEN name = 'Dr. Sahil Prajapati' THEN 0 ELSE 1 END, specialty, name"
    with get_db_connection() as connection:
        rows = connection.execute(query, params).fetchall()
    return [dict(row) for row in rows]


def get_doctor_by_id(doctor_id):
    if not doctor_id:
        return None
    with get_db_connection() as connection:
        row = connection.execute(
            "SELECT * FROM doctors WHERE id = ?",
            (doctor_id,),
        ).fetchone()
    return dict(row) if row else None


def add_doctor_to_database(name, email, specialty, shift_start, shift_end, slot_minutes):
    with get_db_connection() as connection:
        connection.execute(
            """
            INSERT INTO doctors (
                id, name, email, specialty, shift_start, shift_end,
                slot_minutes, is_available, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)
            """,
            (
                str(uuid4()),
                name.strip(),
                email.lower().strip(),
                specialty,
                shift_start,
                shift_end,
                int(slot_minutes),
                datetime.now().isoformat(timespec="seconds"),
            ),
        )


def save_patient_to_database(patient):
    with get_db_connection() as connection:
        connection.execute(
            """
            INSERT OR REPLACE INTO patients (
                id, name, age, sex, department, symptoms, hr, bp, oxygen, temp,
                pain, priority, acuity, sla, next_action, care_lane, status,
                assigned_doctor_id, assigned_doctor_name, appointment_slot,
                assignment_reason, arrival, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                patient["id"],
                patient["name"],
                patient["age"],
                patient["sex"],
                patient["department"],
                patient["symptoms"],
                patient["hr"],
                patient["bp"],
                patient["oxygen"],
                patient["temp"],
                patient["pain"],
                patient["priority"],
                patient["acuity"],
                patient["sla"],
                patient["next_action"],
                patient["care_lane"],
                patient["status"],
                patient.get("assigned_doctor_id"),
                patient.get("assigned_doctor_name"),
                patient.get("appointment_slot"),
                patient.get("assignment_reason"),
                patient["arrival"],
                patient["created_at"],
            ),
        )


def refresh_patients_from_database():
    st.session_state.patients = load_patients_from_database()
    normalize_patient_records()


def department_specialty(department):
    mapping = {
        "Cardiology": "Cardiology",
        "Trauma": "Trauma",
        "Pediatrics": "Pediatrics",
        "Gynecology": "Gynecology",
        "Emergency": "Emergency",
        "General Medicine": "General Physician",
    }
    return mapping.get(department, "General Physician")


def parse_shift_time(value):
    hour, minute = value.split(":", 1)
    return time(int(hour), int(minute))


def rounded_current_time(slot_minutes):
    now = datetime.now().replace(second=0, microsecond=0)
    remainder = now.minute % slot_minutes
    if remainder:
        now += timedelta(minutes=slot_minutes - remainder)
    return now


def available_slots_for_doctor(doctor):
    today = datetime.now().date()
    slot_minutes = int(doctor["slot_minutes"])
    shift_start = datetime.combine(today, parse_shift_time(doctor["shift_start"]))
    shift_end = datetime.combine(today, parse_shift_time(doctor["shift_end"]))
    current_slot = max(shift_start, rounded_current_time(slot_minutes))
    if current_slot + timedelta(minutes=slot_minutes) > shift_end:
        tomorrow = today + timedelta(days=1)
        shift_start = datetime.combine(tomorrow, parse_shift_time(doctor["shift_start"]))
        shift_end = datetime.combine(tomorrow, parse_shift_time(doctor["shift_end"]))
        current_slot = shift_start
    slots = []
    while current_slot + timedelta(minutes=slot_minutes) <= shift_end:
        slots.append(current_slot)
        current_slot += timedelta(minutes=slot_minutes)
    return slots


def schedule_active_patients():
    doctors = load_doctors_from_database(active_only=True)
    doctor_slots = {doctor["id"]: available_slots_for_doctor(doctor) for doctor in doctors}
    doctor_slot_index = {doctor["id"]: 0 for doctor in doctors}

    active = [
        patient
        for patient in st.session_state.patients
        if patient["status"] != "Discharged"
    ]
    scheduled_patients = sorted(
        active,
        key=lambda item: (-int(item["priority"]), item["created_at"]),
    )

    for patient in scheduled_patients:
        required_specialty = department_specialty(patient["department"])
        candidates = [
            doctor for doctor in doctors if doctor["specialty"] == required_specialty
        ]
        fallback_used = False
        if not candidates:
            candidates = [
                doctor for doctor in doctors if doctor["specialty"] == "General Physician"
            ]
            fallback_used = True

        available_candidates = []
        for doctor in candidates:
            slot_index = doctor_slot_index[doctor["id"]]
            slots = doctor_slots[doctor["id"]]
            if slot_index < len(slots):
                available_candidates.append((slots[slot_index], doctor))

        if not available_candidates and required_specialty != "General Physician":
            fallback_candidates = [
                doctor for doctor in doctors if doctor["specialty"] == "General Physician"
            ]
            for doctor in fallback_candidates:
                slot_index = doctor_slot_index[doctor["id"]]
                slots = doctor_slots[doctor["id"]]
                if slot_index < len(slots):
                    available_candidates.append((slots[slot_index], doctor))
                    fallback_used = True

        if available_candidates:
            slot, doctor = min(available_candidates, key=lambda item: item[0])
            doctor_slot_index[doctor["id"]] += 1
            patient["assigned_doctor_id"] = doctor["id"]
            patient["assigned_doctor_name"] = doctor["name"]
            patient["appointment_slot"] = slot.strftime("%d %b %H:%M")
            if fallback_used:
                patient["assignment_reason"] = (
                    f"Fallback to General Physician; {required_specialty} unavailable"
                )
            else:
                patient["assignment_reason"] = (
                    f"Priority scheduled with {doctor['specialty']} slot"
                )
        else:
            patient["assigned_doctor_id"] = None
            patient["assigned_doctor_name"] = None
            patient["appointment_slot"] = None
            patient["assignment_reason"] = "No available doctor slot"
        save_patient_to_database(patient)

    for patient in st.session_state.patients:
        if patient["status"] == "Discharged":
            patient["assigned_doctor_id"] = None
            patient["assigned_doctor_name"] = None
            patient["appointment_slot"] = None
            patient["assignment_reason"] = "Discharged"
            save_patient_to_database(patient)

    refresh_patients_from_database()


class PriorityScorer:
    """
    Fractional-knapsack scoring:
        ratio = priority_score / need_units
    Higher ratio means higher urgency per unit of resource consumed.
    """

    @staticmethod
    def compute_ratio(priority_score, need_units):
        if need_units <= 0:
            return 0.0
        return round(priority_score / need_units, 4)

    @staticmethod
    def rank_patients(patients, resource_key, needs):
        ranked = []
        for patient in patients:
            need = needs.get(patient["id"], 0.0)
            ratio = PriorityScorer.compute_ratio(patient["priority"], need)
            ranked.append(
                {
                    "patient": patient,
                    "need": need,
                    "ratio": ratio,
                }
            )
        ranked.sort(key=lambda item: item["ratio"], reverse=True)
        return ranked


class ResourceAllocator:
    """
    Fractional Knapsack allocator for divisible hospital resources.
    If a resource is insufficient, the patient still receives the remaining fraction.
    """

    def __init__(self, available_resources):
        self.resources = available_resources

    def allocate(self, patients, needs):
        allocation_report = {}
        fully_served_global = set()
        partially_served_global = set()

        for resource_name, available in self.resources.items():
            resource_needs = needs.get(resource_name, {})
            ranked = PriorityScorer.rank_patients(patients, resource_name, resource_needs)
            remaining = float(available)
            resource_allocation = {}

            for entry in ranked:
                patient = entry["patient"]
                patient_id = patient["id"]
                need = float(entry["need"])

                if need <= 0 or remaining <= 0:
                    continue

                if remaining >= need:
                    allocated = need
                    remaining -= need
                    fulfilled_pct = 100.0
                    fully_served_global.add(patient_id)
                else:
                    allocated = remaining
                    remaining = 0.0
                    fulfilled_pct = round((allocated / need) * 100, 1)
                    partially_served_global.discard(patient_id)
                    partially_served_global.add(patient_id)

                resource_allocation[patient_id] = {
                    "patient_name": patient["name"],
                    "priority_score": patient["priority"],
                    "ratio": entry["ratio"],
                    "needed": round(need, 2),
                    "allocated": round(allocated, 2),
                    "fulfilled_pct": fulfilled_pct,
                    "status": "full" if fulfilled_pct == 100.0 else "partial",
                }

            allocation_report[resource_name] = {
                "available_total": available,
                "remaining_after": round(remaining, 2),
                "allocations": resource_allocation,
            }

        patient_ids = {patient["id"] for patient in patients}
        allocation_report["summary"] = {
            "total_patients": len(patients),
            "fully_served": len(fully_served_global - partially_served_global),
            "partially_served": len(partially_served_global),
            "unserved": len(patient_ids - fully_served_global - partially_served_global),
        }
        return allocation_report


def estimate_resource_needs(patient):
    oxygen_need = 0.0
    if patient["oxygen"] < 88:
        oxygen_need = 8.0
    elif patient["oxygen"] < 92:
        oxygen_need = 5.0
    elif patient["oxygen"] < 95:
        oxygen_need = 3.0

    blood_need = 0.0
    if patient["department"] == "Trauma" or patient["bp"] < 90:
        blood_need = 3.0
    elif patient["bp"] < 105:
        blood_need = 1.5

    medicine_need = 1.0 + (patient["pain"] * 0.4)
    if patient["temp"] >= 101:
        medicine_need += 1.5
    if patient["acuity"] in {"Critical", "Emergent"}:
        medicine_need += 2.0

    return {
        "oxygen": round(oxygen_need, 2),
        "blood": round(blood_need, 2),
        "medicine": round(medicine_need, 2),
    }


def build_resource_needs(patients):
    needs = {"oxygen": {}, "blood": {}, "medicine": {}}
    for patient in patients:
        patient_needs = estimate_resource_needs(patient)
        for resource, amount in patient_needs.items():
            needs[resource][patient["id"]] = amount
    return needs


def default_available_resources():
    active_count = max(1, len(active_patients()))
    return {
        "oxygen": round(active_count * 4.5, 1),
        "blood": round(active_count * 1.5, 1),
        "medicine": round(active_count * 4.0, 1),
    }


def initialize_state():
    initialize_database()
    defaults = {
        "logged_in": False,
        "patients": load_patients_from_database(),
        "page": "dashboard",
        "current_user": None,
        "current_user_email": None,
        "selected_doctor_id": None,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value
    normalize_patient_records()
    if any(
        patient["status"] != "Discharged" and not patient.get("assigned_doctor_id")
        for patient in st.session_state.patients
    ):
        schedule_active_patients()


def normalize_patient_records():
    for patient in st.session_state.get("patients", []):
        if "care_lane" not in patient:
            patient["care_lane"] = assign_care_lane(
                patient["priority"],
                patient["oxygen"],
                patient["department"],
            )
        if "status" not in patient:
            patient["status"] = "Waiting"
        if "arrival" not in patient:
            patient["arrival"] = datetime.now().strftime("%H:%M")
        for key in [
            "assigned_doctor_id",
            "assigned_doctor_name",
            "appointment_slot",
            "assignment_reason",
        ]:
            if key not in patient:
                patient[key] = None


def calculate_priority(hr, bp, oxygen, temp, pain, age):
    score = 0

    if oxygen < 88:
        score += 95
    elif oxygen < 92:
        score += 72
    elif oxygen < 95:
        score += 38

    if hr < 45 or hr > 135:
        score += 56
    elif hr < 55 or hr > 115:
        score += 30

    if bp < 85 or bp > 190:
        score += 62
    elif bp < 100 or bp > 165:
        score += 30

    if temp >= 103 or temp <= 95:
        score += 36
    elif temp >= 101:
        score += 18

    score += int(pain * 4.2)

    if age >= 70:
        score += 12
    elif age <= 5:
        score += 15

    return min(300, score)


def classify_acuity(priority):
    if priority >= 185:
        return {
            "label": "Critical",
            "color": "#b42318",
            "sla": "Immediate bed assignment",
            "action": "Activate resuscitation bay and notify senior clinician.",
        }
    if priority >= 125:
        return {
            "label": "Emergent",
            "color": "#c2410c",
            "sla": "Clinician review within 10 minutes",
            "action": "Move to monitored care and prepare IV access.",
        }
    if priority >= 70:
        return {
            "label": "Urgent",
            "color": "#b7791f",
            "sla": "Assessment within 30 minutes",
            "action": "Queue for triage nurse reassessment and diagnostics.",
        }
    return {
        "label": "Routine",
        "color": "#287d3c",
        "sla": "Standard outpatient queue",
        "action": "Keep under observation and review as capacity allows.",
    }


def add_patient(record):
    priority = calculate_priority(
        record["hr"],
        record["bp"],
        record["oxygen"],
        record["temp"],
        record["pain"],
        record["age"],
    )
    acuity = classify_acuity(priority)
    lane = assign_care_lane(priority, record["oxygen"], record["department"])
    patient = {
        **record,
        "id": str(uuid4()),
        "priority": priority,
        "acuity": acuity["label"],
        "sla": acuity["sla"],
        "next_action": acuity["action"],
        "care_lane": lane,
        "status": "Waiting",
        "arrival": datetime.now().strftime("%H:%M"),
        "created_at": datetime.now().isoformat(timespec="seconds"),
    }
    st.session_state.patients.append(patient)
    save_patient_to_database(patient)
    schedule_active_patients()


def assign_care_lane(priority, oxygen, department):
    if priority >= 185 or oxygen < 88:
        return "Resuscitation"
    if department in {"Cardiology", "Trauma"} or priority >= 125:
        return "Monitored care"
    if priority >= 70:
        return "Fast-track diagnostics"
    return "Observation"


def seed_demo_data():
    if st.session_state.patients:
        return

    demo_patients = [
        {
            "name": "Riya Mehta",
            "age": 72,
            "sex": "Female",
            "department": "Emergency",
            "symptoms": "Shortness of breath, chest tightness",
            "hr": 142,
            "bp": 82,
            "oxygen": 86,
            "temp": 99.5,
            "pain": 8,
        },
        {
            "name": "Aman Shah",
            "age": 34,
            "sex": "Male",
            "department": "Trauma",
            "symptoms": "Motorbike fall, shoulder pain",
            "hr": 112,
            "bp": 128,
            "oxygen": 96,
            "temp": 98.9,
            "pain": 7,
        },
        {
            "name": "Noor Khan",
            "age": 6,
            "sex": "Female",
            "department": "Pediatrics",
            "symptoms": "High fever and vomiting",
            "hr": 124,
            "bp": 96,
            "oxygen": 94,
            "temp": 102.4,
            "pain": 5,
        },
    ]
    for patient in demo_patients:
        add_patient(patient)


def active_patients():
    return [patient for patient in st.session_state.patients if patient["status"] != "Discharged"]


def status_counts():
    active = active_patients()
    average_score = round(sum(item["priority"] for item in active) / len(active)) if active else 0
    return {
        "total": len(active),
        "critical": sum(1 for item in active if item["acuity"] == "Critical"),
        "in_treatment": sum(1 for item in active if item["status"] == "In Treatment"),
        "waiting": sum(1 for item in active if item["status"] == "Waiting"),
        "average_score": average_score,
    }


def acuity_counts(patients):
    levels = ["Critical", "Emergent", "Urgent", "Routine"]
    return {level: sum(1 for patient in patients if patient["acuity"] == level) for level in levels}


def lane_counts(patients):
    lanes = ["Resuscitation", "Monitored care", "Fast-track diagnostics", "Observation"]
    return {lane: sum(1 for patient in patients if patient["care_lane"] == lane) for lane in lanes}


def queue_pressure(counts):
    score = counts["critical"] * 35 + counts["waiting"] * 9 + counts["in_treatment"] * 5
    if score >= 85:
        return "High", "Open surge protocol and reserve monitored beds."
    if score >= 45:
        return "Moderate", "Keep one clinician focused on waiting-room reassessment."
    return "Stable", "Queue is within normal operating range."


def metric_card(label, value, note):
    st.markdown(
        f"""
        <div class="metric">
            <div class="metric-label">{escape(label)}</div>
            <div class="metric-value">{escape(str(value))}</div>
            <div class="metric-note">{escape(note)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_acuity_distribution(patients):
    counts = acuity_counts(patients)
    total = max(1, sum(counts.values()))
    colors = {
        "Critical": "#b42318",
        "Emergent": "#c2410c",
        "Urgent": "#b7791f",
        "Routine": "#287d3c",
    }
    rows = []
    for label, count in counts.items():
        percent = round((count / total) * 100)
        rows.append(
            (
                '<div class="acuity-row">'
                f"<strong>{escape(label)}</strong>"
                '<div class="bar-shell">'
                f'<div class="bar-fill" style="width:{percent}%; background:{colors[label]};"></div>'
                "</div>"
                f"<span>{count}</span>"
                "</div>"
            )
        )

    st.markdown(
        (
            '<div class="panel" style="margin-top:.75rem;">'
            '<div class="eyebrow">Risk Distribution</div>'
            '<p class="section-title">Patient severity overview</p>'
            f"{''.join(rows)}"
            "</div>"
        ),
        unsafe_allow_html=True,
    )


def render_patient_card(patient, compact=False):
    color = classify_acuity(patient["priority"])["color"]
    symptoms = escape(patient["symptoms"] or "No symptoms recorded")
    doctor_name = patient.get("assigned_doctor_name") or "Unassigned"
    appointment_slot = patient.get("appointment_slot") or "Pending"
    assignment_reason = patient.get("assignment_reason") or "Awaiting scheduling"
    st.markdown(
        f"""
        <div class="patient-card" style="border-left:5px solid {color};">
            <div class="patient-row">
                <div>
                    <div class="patient-name">{escape(patient["name"])}</div>
                    <div class="patient-meta">
                        {escape(str(patient["age"]))} yrs · {escape(patient["sex"])} ·
                        {escape(patient["department"])} · Arrived {escape(patient["arrival"])}
                    </div>
                </div>
                <div style="display:flex; gap:.45rem; flex-wrap:wrap; justify-content:flex-end;">
                    <span class="status-chip">{escape(patient["status"])}</span>
                    <span class="badge" style="background:{color};">{escape(patient["acuity"])}</span>
                </div>
            </div>
            <div class="vitals">
                <div class="vital"><span>Score</span><strong>{patient["priority"]}</strong></div>
                <div class="vital"><span>Heart Rate</span><strong>{patient["hr"]} bpm</strong></div>
                <div class="vital"><span>BP</span><strong>{patient["bp"]} mmHg</strong></div>
                <div class="vital"><span>SpO2</span><strong>{patient["oxygen"]}%</strong></div>
            </div>
            <div class="recommendation">
                <strong>{escape(patient["care_lane"])} · {escape(patient["sla"])}</strong><br>
                {escape(patient["next_action"])}
            </div>
            <div class="recommendation" style="border-left-color:#0a7a78; background:#f2faf8;">
                <strong>Doctor: {escape(doctor_name)} · Slot: {escape(appointment_slot)}</strong><br>
                {escape(assignment_reason)}
            </div>
            {"<div class='patient-meta' style='margin-top:.75rem;'>Symptoms: " + symptoms + "</div>" if not compact else ""}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_doctor_management(active_queue):
    doctors = load_doctors_from_database()
    if not doctors:
        st.markdown(
            """
            <div class="empty-state">
                No doctors are available. Add a doctor to begin scheduling.
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    st.markdown(
        """
        <div class="section-head">
            <div>
                <div class="eyebrow">Doctor Management</div>
                <p class="section-title">Add doctors and inspect assigned slots</p>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.form("add_doctor_form"):
        st.markdown("#### Add doctor")
        c1, c2 = st.columns(2)
        with c1:
            doctor_name = st.text_input("Doctor name")
            doctor_email = st.text_input("Doctor email")
            specialty = st.selectbox(
                "Specialty",
                [
                    "General Physician",
                    "Emergency",
                    "Trauma",
                    "Cardiology",
                    "Pediatrics",
                    "Gynecology",
                ],
            )
        with c2:
            shift_start = st.time_input("Shift start", value=time(9, 0))
            shift_end = st.time_input("Shift end", value=time(17, 0))
            slot_minutes = st.number_input("Slot minutes", min_value=10, max_value=60, value=20, step=5)
        add_doctor = st.form_submit_button("Add doctor")

    if add_doctor:
        clean_email = doctor_email.lower().strip()
        if len(doctor_name.strip()) < 3:
            st.warning("Enter doctor name.")
        elif not EMAIL_PATTERN.match(clean_email):
            st.warning("Enter a valid doctor email.")
        elif shift_start >= shift_end:
            st.warning("Shift end must be after shift start.")
        else:
            try:
                add_doctor_to_database(
                    doctor_name,
                    clean_email,
                    specialty,
                    shift_start.strftime("%H:%M"),
                    shift_end.strftime("%H:%M"),
                    slot_minutes,
                )
                schedule_active_patients()
                st.success("Doctor added and schedule refreshed.")
                st.rerun()
            except sqlite3.IntegrityError:
                st.error("A doctor with this email already exists.")

    doctors = load_doctors_from_database()
    if not st.session_state.selected_doctor_id and doctors:
        st.session_state.selected_doctor_id = doctors[0]["id"]

    st.markdown("#### Doctors")
    columns = st.columns(min(4, max(1, len(doctors))))
    for index, doctor in enumerate(doctors):
        with columns[index % len(columns)]:
            label = f"{doctor['name']} · {doctor['specialty']}"
            if doctor["name"] == "Dr. Sahil Prajapati":
                label = f"{doctor['name']} · Senior Gynecologist"
            if st.button(label, key=f"select_doctor_{doctor['id']}", width="stretch"):
                st.session_state.selected_doctor_id = doctor["id"]
                st.rerun()

    selected_doctor = get_doctor_by_id(st.session_state.selected_doctor_id)
    if not selected_doctor:
        return

    assigned = [
        patient
        for patient in active_queue
        if patient.get("assigned_doctor_id") == selected_doctor["id"]
    ]
    assigned = sorted(
        assigned,
        key=lambda patient: (patient.get("appointment_slot") or "99:99", -int(patient["priority"])),
    )

    senior_note = ""
    if selected_doctor["name"] == "Dr. Sahil Prajapati":
        senior_note = " · Main senior and prestigious doctor of the hospital"

    st.markdown(
        f"""
        <div class="panel" style="margin-top:1rem;">
            <div class="section-head">
                <div>
                    <div class="eyebrow">{escape(selected_doctor["specialty"])}</div>
                    <p class="section-title">{escape(selected_doctor["name"])}{escape(senior_note)}</p>
                    <div class="subtle">Shift {escape(selected_doctor["shift_start"])} - {escape(selected_doctor["shift_end"])} · {selected_doctor["slot_minutes"]} minute slots</div>
                </div>
                <span class="status-chip">{len(assigned)} assigned</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    slot_rows = [
        {
            "Slot": patient.get("appointment_slot") or "Pending",
            "Patient": patient["name"],
            "Priority": patient["priority"],
            "Department": patient["department"],
            "Acuity": patient["acuity"],
            "Status": patient["status"],
            "Reason": patient.get("assignment_reason") or "Scheduled",
        }
        for patient in assigned
    ]
    if slot_rows:
        st.dataframe(slot_rows, width="stretch", hide_index=True)
    else:
        st.caption("No patients are assigned to this doctor yet.")


def render_resource_allocation(patients):
    if not patients:
        st.caption("No active patients available for resource allocation.")
        return

    available_resources = default_available_resources()
    needs = build_resource_needs(patients)
    report = ResourceAllocator(available_resources).allocate(patients, needs)
    summary = report["summary"]

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        metric_card("Patients", summary["total_patients"], "Included in allocation")
    with c2:
        metric_card("Fully served", summary["fully_served"], "All required resources")
    with c3:
        metric_card("Partial", summary["partially_served"], "Received limited supply")
    with c4:
        metric_card("Unserved", summary["unserved"], "No allocated units")

    for resource_name, data in report.items():
        if resource_name == "summary":
            continue
        st.markdown(
            f"""
            <div class="section-head">
                <div>
                    <div class="eyebrow">{escape(resource_name)}</div>
                    <p class="section-title">Available {data["available_total"]} · Remaining {data["remaining_after"]}</p>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        rows = [
            {
                "Patient": info["patient_name"],
                "Priority": info["priority_score"],
                "Need": info["needed"],
                "Allocated": info["allocated"],
                "Fulfilled": f"{info['fulfilled_pct']}%",
                "Ratio": info["ratio"],
                "Status": info["status"].title(),
            }
            for info in data["allocations"].values()
        ]
        if rows:
            st.dataframe(rows, width="stretch", hide_index=True)
        else:
            st.caption(f"No {resource_name} need detected.")


def login_page():
    left, right = st.columns([1.08, 0.76], gap="large")
    with left:
        st.markdown(
            """
            <div class="login-visual">
                <div>
                    <div class="login-mark" aria-label="ALGO-MED logo"></div>
                    <div class="eyebrow">Clinical Operations</div>
                    <h1>ALGO-MED</h1>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with right:
        with st.container(border=True):
            st.markdown(
                """
                <div class="auth-heading">
                    <div class="eyebrow">Secure access</div>
                    <h2>Sign in</h2>
                    <p>Manage the active queue, register patients, and review clinical priority.</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
            tab_login, tab_signup = st.tabs(["Login", "Create account"])

            with tab_login:
                with st.form("login_form"):
                    email = st.text_input("Email", key="login_email")
                    password = st.text_input("Password", type="password", key="login_password")
                    submitted = st.form_submit_button("Sign in")

                if submitted:
                    clean_email = email.lower().strip()
                    if clean_email == "admin":
                        clean_email = "admin@algomed.local"
                    user = get_user_by_email(clean_email)
                    if user and verify_password(password, user["password_hash"]):
                        if user["role"] != "admin":
                            st.error("Doctor login is disabled. Please contact the admin.")
                            return
                        st.session_state.logged_in = True
                        st.session_state.current_user = user["name"]
                        st.session_state.current_user_email = user["email"]
                        st.session_state.page = "dashboard"
                        st.rerun()
                    st.error("Email or password is incorrect.")

            with tab_signup:
                with st.form("signup_request_form"):
                    full_name = st.text_input("Full name")
                    signup_email = st.text_input("Email address")
                    new_password = st.text_input("Password", type="password")
                    confirm_password = st.text_input("Confirm password", type="password")
                    created = st.form_submit_button("Create account")

                if created:
                    clean_name = full_name.strip()
                    clean_email = signup_email.lower().strip()
                    if len(clean_name) < 2:
                        st.warning("Enter your full name.")
                    elif not EMAIL_PATTERN.match(clean_email):
                        st.warning("Enter a valid email address.")
                    elif len(new_password) < 6:
                        st.warning("Password must be at least 6 characters.")
                    elif new_password != confirm_password:
                        st.warning("Passwords do not match.")
                    elif get_user_by_email(clean_email):
                        st.warning("An account with this email already exists.")
                    else:
                        create_user(clean_name, clean_email, new_password)
                        st.session_state.logged_in = True
                        st.session_state.current_user = clean_name
                        st.session_state.current_user_email = clean_email
                        st.session_state.page = "dashboard"
                        st.rerun()


def header():
    username = st.session_state.current_user or "clinical user"
    counts = status_counts()
    pressure, _ = queue_pressure(counts)
    st.markdown(
        f"""
        <div class="app-header">
            <div class="brand-lockup">
                <div class="brand-mark" aria-label="ALGO-MED logo"></div>
                <div>
                    <div class="eyebrow">Emergency Triage Queue</div>
                    <p class="headline">ALGO-MED Command Dashboard</p>
                    <div class="subtle">Signed in as {escape(username)} · Admin · v{APP_VERSION}</div>
                </div>
            </div>
            <div class="header-actions">
                <div class="live-pill"><span class="live-dot"></span>{escape(pressure)} queue pressure</div>
                <div class="subtle">{datetime.now().strftime("%d %b %Y · %H:%M")}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def sidebar_form():
    with st.sidebar:
        st.markdown("### Register patient")
        with st.form("patient_intake_form", clear_on_submit=True):
            name = st.text_input("Patient name")
            age = st.number_input("Age", min_value=0, max_value=120, value=35, step=1)
            sex = st.selectbox("Sex", ["Female", "Male", "Other"])
            department = st.selectbox(
                "Department",
                ["Emergency", "Trauma", "Cardiology", "Pediatrics", "Gynecology", "General Medicine"],
            )
            symptoms = st.text_area("Presenting symptoms", height=90)

            st.markdown("#### Vitals")
            hr = st.slider("Heart rate", 30, 210, 88)
            bp = st.slider("Systolic blood pressure", 60, 230, 120)
            oxygen = st.slider("Oxygen saturation", 70, 100, 97)
            temp = st.slider("Temperature (F)", 94.0, 106.0, 98.6, step=0.1)
            pain = st.slider("Pain score", 0, 10, 3)

            submitted = st.form_submit_button("Add to queue")

        if submitted:
            if not name.strip():
                st.error("Patient name is required.")
            elif not symptoms.strip():
                st.error("Symptoms are required for clinical handoff.")
            else:
                add_patient(
                    {
                        "name": name.strip(),
                        "age": int(age),
                        "sex": sex,
                        "department": department,
                        "symptoms": symptoms.strip(),
                        "hr": int(hr),
                        "bp": int(bp),
                        "oxygen": int(oxygen),
                        "temp": float(temp),
                        "pain": int(pain),
                    }
                )
                st.success("Patient added to the triage queue.")

        st.divider()
        if st.button("Load sample data", width="stretch"):
            seed_demo_data()
            st.rerun()
        if st.button("Logout", width="stretch"):
            st.session_state.logged_in = False
            st.session_state.current_user = None
            st.session_state.current_user_email = None
            st.rerun()


def dashboard_page():
    header()
    sidebar_form()

    counts = status_counts()
    pressure, pressure_action = queue_pressure(counts)
    active_queue = get_priority_queue(active_patients())
    next_patient = get_next_patient(active_queue)

    col_a, col_b, col_c, col_d, col_e = st.columns(5)
    with col_a:
        metric_card("Active patients", counts["total"], "Currently visible in triage")
    with col_b:
        metric_card("Critical cases", counts["critical"], "Need immediate attention")
    with col_c:
        metric_card("In treatment", counts["in_treatment"], "Already assigned")
    with col_d:
        metric_card("Waiting", counts["waiting"], "Not yet picked up")
    with col_e:
        metric_card("Avg score", counts["average_score"], f"{pressure} pressure")

    st.write("")
    st.markdown(
        f"""
        <div class="panel">
            <div class="section-head">
                <div>
                    <div class="eyebrow">Command Summary</div>
                    <p class="section-title">Queue health and risk distribution</p>
                </div>
                <span class="status-chip">{escape(pressure)} pressure</span>
            </div>
            <div class="subtle">{escape(pressure_action)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    render_acuity_distribution(active_queue)

    queue_col, action_col = st.columns([1.28, 0.82], gap="large")
    with queue_col:
        st.markdown(
            """
            <div class="section-head">
                <div>
                    <div class="eyebrow">Live Queue</div>
                    <p class="section-title">Patients sorted by clinical risk</p>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        search_col, filter_col = st.columns([1.2, 0.8])
        with search_col:
            search = st.text_input("Search patient", placeholder="Name, department, or symptom")
        with filter_col:
            acuity_filter = st.selectbox("Acuity filter", ["All", "Critical", "Emergent", "Urgent", "Routine"])

        filtered_queue = active_queue
        if search:
            term = search.lower().strip()
            filtered_queue = [
                patient
                for patient in filtered_queue
                if term in patient["name"].lower()
                or term in patient["department"].lower()
                or term in patient["symptoms"].lower()
            ]
        if acuity_filter != "All":
            filtered_queue = [patient for patient in filtered_queue if patient["acuity"] == acuity_filter]

        if not filtered_queue:
            st.markdown(
                """
                <div class="empty-state">
                    No matching patients in the active queue. Adjust the search or add a new intake from the sidebar.
                </div>
                """,
                unsafe_allow_html=True,
            )
        for patient in filtered_queue:
            render_patient_card(patient)
            c1, c2, c3, c4 = st.columns([1, 1, 1, 2.4])
            if c1.button("Start care", key=f"care_{patient['id']}"):
                patient["status"] = "In Treatment"
                save_patient_to_database(patient)
                refresh_patients_from_database()
                st.rerun()
            if c2.button("Escalate", key=f"escalate_{patient['id']}"):
                patient["priority"] = min(300, patient["priority"] + 24)
                acuity = classify_acuity(patient["priority"])
                patient["acuity"] = acuity["label"]
                patient["sla"] = acuity["sla"]
                patient["next_action"] = acuity["action"]
                patient["care_lane"] = assign_care_lane(
                    patient["priority"],
                    patient["oxygen"],
                    patient["department"],
                )
                save_patient_to_database(patient)
                schedule_active_patients()
                st.rerun()
            if c3.button("Discharge", key=f"discharge_{patient['id']}"):
                patient["status"] = "Discharged"
                save_patient_to_database(patient)
                schedule_active_patients()
                st.rerun()
            c4.caption(
                f"{patient['care_lane']} · {patient.get('assigned_doctor_name') or 'Unassigned'} · "
                f"Slot {patient.get('appointment_slot') or 'Pending'}"
            )

    with action_col:
        st.markdown(
            """
            <div class="section-head">
                <div>
                    <div class="eyebrow">Decision Support</div>
                    <p class="section-title">Next clinical action</p>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if next_patient:
            render_patient_card(next_patient, compact=True)
            st.markdown(
                f"""
                <div class="panel">
                    <div class="eyebrow">Business Logic</div>
                    <p class="section-title">Why this patient is first</p>
                    <div class="subtle">
                        {escape(next_patient["name"])} currently has the highest active priority score.
                        The ranking considers oxygen saturation, heart rate, systolic pressure,
                        temperature, pain score, age risk, and live status. Discharged patients
                        stay in the registry but are removed from operational prioritization.
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                """
                <div class="empty-state">
                    No active patients. Register a patient from the sidebar or load sample data to preview the workflow.
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.write("")
    with st.expander("Doctor allocation board", expanded=True):
        allocation_rows = [
            {
                "Patient": patient["name"],
                "Priority": patient["priority"],
                "Department": patient["department"],
                "Acuity": patient["acuity"],
                "Doctor": patient.get("assigned_doctor_name") or "Unassigned",
                "Slot": patient.get("appointment_slot") or "Pending",
                "Reason": patient.get("assignment_reason") or "Awaiting scheduling",
                "Status": patient["status"],
            }
            for patient in active_queue
        ]
        if allocation_rows:
            st.dataframe(allocation_rows, width="stretch", hide_index=True)
        else:
            st.caption("No active allocations yet.")

    with st.expander("Doctor management", expanded=True):
        render_doctor_management(active_queue)

    with st.expander("Resource allocation", expanded=True):
        render_resource_allocation(active_queue)

    with st.expander("Patient registry audit trail", expanded=False):
        rows = [
            {
                "Name": patient["name"],
                "Age": patient["age"],
                "Department": patient["department"],
                "Acuity": patient["acuity"],
                "Priority": patient["priority"],
                "Care Lane": patient["care_lane"],
                "Doctor": patient.get("assigned_doctor_name") or "Unassigned",
                "Slot": patient.get("appointment_slot") or "Pending",
                "Status": patient["status"],
                "Arrival": patient["arrival"],
                "Symptoms": patient["symptoms"],
            }
            for patient in st.session_state.patients
        ]
        if rows:
            st.dataframe(rows, width="stretch", hide_index=True)
        else:
            st.caption("No patient records yet.")


inject_styles()
initialize_state()

if st.session_state.logged_in:
    dashboard_page()
else:
    login_page()
