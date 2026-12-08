"""
frontend.py - clean, responsive interface styling and reusable UI components.
All database operations remain in app.py; this file only controls presentation.
"""
import base64
import math
from pathlib import Path

import streamlit as st

from database import MEDICAL_CONDITIONS, save_medical_history

# Kept for compatibility with the existing project structure.
BACKGROUND_IMAGE = Path(__file__).resolve().parent / "assets" / "background.png"
PAGE_SIZE = 10


def get_img_as_base64(file):
    with open(file, "rb") as f:
        return base64.b64encode(f.read()).decode()


def apply_theme():
    """Apply a dark, high-contrast theme with clear input focus states."""
    st.markdown(
        """
        <style>
        :root { --brand:#ef4444; --brand-dark:#dc2626; --ink:#f1f5f9; --muted:#a8b3c4; --surface:#1e293b; --canvas:#0b1220; --line:#334155; }
        .stApp { background:var(--canvas) !important; color:var(--ink) !important; }
        [data-testid="stHeader"] { background:rgba(11,18,32,.96) !important; }
        .block-container { max-width:1440px; padding-top:2rem; padding-bottom:3rem; }
        h1,h2,h3 { color:#f8fafc !important; letter-spacing:-.025em; font-weight:800 !important; }
        p,label,span,li { color:inherit; }
        [data-testid="stCaptionContainer"] p { color:var(--muted) !important; }
        [data-testid="stSidebar"] { background:#111c2e !important; border-right:1px solid var(--line); }
        [data-testid="stSidebar"] * { color:#e2e8f0; }
        [data-testid="stMetric"] { background:#1e293b; border:1px solid #334155; border-radius:16px; padding:18px 20px; box-shadow:0 5px 18px rgba(0,0,0,.18); }
        [data-testid="stMetricLabel"] { color:#a8b3c4 !important; font-weight:600; }
        [data-testid="stMetricValue"] { color:#f8fafc !important; font-weight:800; }
        div[data-testid="stVerticalBlockBorderWrapper"] { border-color:#334155 !important; border-radius:16px !important; background:#1e293b !important; box-shadow:0 5px 18px rgba(0,0,0,.16); }
        div.stButton > button,div.stFormSubmitButton > button { border-radius:10px !important; border:1px solid var(--brand) !important; background:var(--brand) !important; color:#fff !important; font-weight:750 !important; min-height:2.65rem; }
        div.stButton > button:hover,div.stFormSubmitButton > button:hover { background:var(--brand-dark) !important; border-color:var(--brand-dark) !important; color:#fff !important; }
        div.stButton > button:disabled { background:#334155 !important; color:#94a3b8 !important; border-color:#334155 !important; }
        [data-testid="stTextInput"] input,[data-testid="stNumberInput"] input,[data-testid="stTextArea"] textarea,[data-testid="stDateInput"] input { background:#0f172a !important; color:#f8fafc !important; border:1px solid #475569 !important; border-radius:10px !important; caret-color:#fb7185 !important; }
        [data-testid="stTextInput"] input::placeholder,[data-testid="stTextArea"] textarea::placeholder { color:#94a3b8 !important; opacity:1; }
        [data-testid="stSelectbox"] > div,[data-testid="stMultiSelect"] > div,[data-testid="stNumberInput"] button { background:#0f172a !important; color:#f8fafc !important; border-radius:10px !important; }
        [data-testid="stSelectbox"] *,[data-testid="stMultiSelect"] *,[data-testid="stDateInput"] * { color:#f1f5f9 !important; }
        [data-testid="stCheckbox"] label p,[data-testid="stRadio"] label p { color:#e2e8f0 !important; }
        div[data-testid="stRadio"] > div[role="radiogroup"] { display:flex; flex-wrap:wrap; gap:8px; padding:8px; background:#172337; border:1px solid #334155; border-radius:14px; box-shadow:0 4px 14px rgba(0,0,0,.18); }
        div[data-testid="stRadio"] > div[role="radiogroup"] label { background:#263449; border:1px solid #3b4b61; border-radius:10px; padding:9px 15px; margin:0; }
        div[data-testid="stRadio"] > div[role="radiogroup"] label:has(input:checked) { background:#b91c1c; border-color:#ef4444; }
        div[data-testid="stRadio"] > div[role="radiogroup"] label:has(input:checked) p,div[data-testid="stRadio"] > div[role="radiogroup"] label:has(input:checked) span { color:#fff !important; font-weight:750; }
        div[data-testid="stRadio"] > div[role="radiogroup"] label > div:first-child { display:none; }
        [data-testid="stExpander"] { border:1px solid #334155 !important; border-radius:12px !important; background:#1e293b !important; }
        [data-testid="stExpander"] summary,[data-testid="stExpander"] summary p { color:#f1f5f9 !important; }
        a { color:#fca5a5 !important; }
        *:focus-visible { outline:2px solid #fb7185 !important; outline-offset:2px !important; }
        hr { border-color:#334155 !important; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def emergency_badge():
    """Red EMERGENCY label shown above urgent requests."""
    st.markdown(
        '<span style="display:inline-block;background:#fff1f2;color:#be123c;'
        'border:1px solid #fecdd3;padding:5px 11px;border-radius:999px;'
        'font-size:12px;font-weight:800;letter-spacing:.04em;">'
        '&#128680; EMERGENCY</span>',
        unsafe_allow_html=True,
    )


def paginate(items, key, signature):
    total_pages = max(1, math.ceil(len(items) / PAGE_SIZE))
    if st.session_state.get(f"{key}_sig") != signature:
        st.session_state[f"{key}_sig"] = signature
        st.session_state[f"{key}_page"] = 1
    page = min(max(st.session_state.get(f"{key}_page", 1), 1), total_pages)
    st.session_state[f"{key}_page"] = page
    start = (page - 1) * PAGE_SIZE
    return items[start:start + PAGE_SIZE], page, total_pages


def pager(key, page, total_pages):
    if total_pages <= 1:
        return
    c1, c2, c3 = st.columns([1, 2, 1])
    with c1:
        if st.button("← Previous", key=f"{key}_prev", disabled=page <= 1, use_container_width=True):
            st.session_state[f"{key}_page"] = page - 1
            st.rerun()
    with c2:
        st.markdown(
            f"<div style='text-align:center;padding:.55rem;color:#64748b;font-weight:650;'>"
            f"Page {page} of {total_pages}</div>",
            unsafe_allow_html=True,
        )
    with c3:
        if st.button("Next →", key=f"{key}_next", disabled=page >= total_pages, use_container_width=True):
            st.session_state[f"{key}_page"] = page + 1
            st.rerun()


def medical_history_form(user_id, existing, key, button_label, success_message):
    previous = [c.strip() for c in existing[0].split(",")] if existing and existing[0] else []
    previous = [c for c in previous if c in MEDICAL_CONDITIONS]
    conditions = st.multiselect(
        "Existing medical conditions (choose 'None' if you have none)",
        MEDICAL_CONDITIONS,
        default=previous,
        key=f"{key}_cond",
    )
    other_details = st.text_area(
        "Details of any condition marked 'Other' (optional)",
        value=(existing[1] or "") if existing else "",
        key=f"{key}_other",
    )
    medications = st.text_input(
        "Current medications (write 'None' if you take none)",
        value=(existing[2] or "") if existing else "",
        key=f"{key}_meds",
    )
    allergies = st.text_input(
        "Allergies (write 'None' if you have none)",
        value=(existing[3] or "") if existing else "",
        key=f"{key}_allergy",
    )
    recent_procedure = st.selectbox(
        "Surgery, blood transfusion, tattoo or piercing in the last 6 months?",
        ["No", "Yes"],
        index=1 if existing and existing[4] == "Yes" else 0,
        key=f"{key}_recent",
    )
    if st.button(button_label, key=f"{key}_save"):
        if not (conditions and medications.strip() and allergies.strip()):
            st.warning("Please fill in all required fields.")
        elif "None" in conditions and len(conditions) > 1:
            st.error("You cannot choose 'None' together with other conditions.")
        elif "Other" in conditions and not other_details.strip():
            st.error("Please give details for the condition marked 'Other'.")
        else:
            save_medical_history(
                user_id, conditions, other_details.strip(),
                medications.strip(), allergies.strip(), recent_procedure
            )
            st.session_state.flash = success_message
            st.rerun()
