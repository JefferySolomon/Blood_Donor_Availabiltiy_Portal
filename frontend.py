"""
frontend.py - how the app looks: the neon theme (background image + CSS) and the reusable
interface pieces (emergency badge, pagination controls, medical-history form).
"""
import base64
import math
from pathlib import Path

import streamlit as st

from database import MEDICAL_CONDITIONS, save_medical_history

BACKGROUND_IMAGE = Path(__file__).resolve().parent / "assets" / "background.png"
PAGE_SIZE = 10                # items per page in the lists


def get_img_as_base64(file):
    with open(file, "rb") as f:
        return base64.b64encode(f.read()).decode()


def apply_theme():
    """Injects the background image and the CSS. Call once, right after st.set_page_config."""
    if BACKGROUND_IMAGE.exists():            # the app still works if the image is missing
        css = """
<style>
     .stApp{
     background-image: url("data:image/png;base64,PLACEHOLDER");
     background-size: cover;
     background-position: center;
     background-repeat: no-repeat;
     background-attachment: fixed;
     }
</style>
""".replace("PLACEHOLDER", get_img_as_base64(BACKGROUND_IMAGE))
        st.markdown(css, unsafe_allow_html=True)

    st.markdown(
        """
        <style>
        header[data-testid="stHeader"], [data-testid="stHeader"] {
            background-color: transparent !important;
            background: transparent !important;
        }

        html, body, [class*="css"]  {
            font-family: 'Helvetica Neue', Arial, sans-serif !important;
        }

        [data-testid="stTitle"] {
            color: #00F2FE !important;
            font-family: 'Helvetica Neue', Arial, sans-serif !important;
            font-weight: 700 !important;
            font-size: 38px !important;
            text-shadow: 0 0 10px rgba(0, 242, 254, 0.4);
        }

        [data-testid="stSubheader"] {
            color: #E0F7FA !important;
            font-family: 'Georgia', serif !important;
            font-weight: 400 !important;
            font-size: 20px !important;
        }

        [data-testid="stTextInput"] > div,
        [data-testid="stNumberInput"] > div,
        [data-testid="stSelectbox"] > div,
        [data-testid="stTextArea"] > div,
        div[data-baseweb="input"],
        div[data-baseweb="select"],
        div[data-baseweb="textarea"] {
            background-color: rgba(255, 255, 255, 0.12) !important;
            background: rgba(255, 255, 255, 0.12) !important;
            border: 1px solid rgba(0, 242, 254, 0.4) !important;   
            border-radius: 8px !important;
            backdrop-filter: blur(4px) !important;
        }

        [data-testid="stTextInput"] > div:focus-within,
        [data-testid="stNumberInput"] > div:focus-within,
        [data-testid="stSelectbox"] > div:focus-within,
        [data-testid="stTextArea"] > div:focus-within,
        div[data-baseweb="input"]:focus-within,
        div[data-baseweb="select"]:focus-within,
        div[data-baseweb="textarea"]:focus-within {
            border: 2px solid #00F2FE !important;
            box-shadow: 0 0 12px rgba(0, 242, 254, 0.6) !important;
        }

        div[data-baseweb="input"] *, 
        div[data-baseweb="select"] *, 
        div[data-baseweb="textarea"] *, 
        input, 
        textarea {
            color: #FFFFFF !important;
            font-size: 16px !important;
            background-color: transparent !important;
            background: transparent !important;
            -webkit-text-fill-color: #FFFFFF !important;
        }

        div[data-testid="stTextInputRootElement"] button {
            color: #00F2FE !important;
            background-color: transparent !important;
            background: transparent !important;
        }

        input::placeholder, textarea::placeholder {
            color: rgba(255, 255, 255, 0.5) !important;
            -webkit-text-fill-color: rgba(255, 255, 255, 0.5) !important;
        }

        div[data-baseweb="popover"], div[data-baseweb="menu"], ul[role="listbox"] {
            background-color: #0c1c2e !important; 
            border: 1px solid rgba(0, 242, 254, 0.5) !important;
            border-radius: 8px !important;
        }

        div[data-baseweb="popover"] li, ul[role="listbox"] li, [data-baseweb="menu"] li {
            color: #FFFFFF !important;
            background-color: transparent !important;
            font-size: 15px !important;
        }

        div[data-baseweb="popover"] li:hover, ul[role="listbox"] li:hover, [data-baseweb="menu"] li:hover {
            background-color: rgba(0, 242, 254, 0.2) !important;
            color: #00F2FE !important;
        }

        [data-testid="stSidebar"] {
            background-color: rgba(12, 28, 46, 0.85) !important; 
            border-right: 1px solid rgba(0, 242, 254, 0.3) !important; 
            backdrop-filter: blur(10px) !important;
        }

        [data-testid="stSidebar"] label p, 
        [data-testid="stSidebar"] span, 
        [data-testid="stSidebar"] h1, 
        [data-testid="stSidebar"] h2, 
        [data-testid="stSidebar"] h3 {
            color: #FFFFFF !important;
        }

        div.stButton > button {
            background: linear-gradient(135deg, #FF2E93 0%, #FF8E53 100%) !important;
            color: #FFFFFF !important;
            font-weight: bold !important;
            font-size: 16px !important;
            border-radius: 8px !important;
            border: none !important;
            padding: 12px 32px !important;
            box-shadow: 0 4px 15px rgba(255, 46, 147, 0.4) !important;
            transition: all 0.3s ease-in-out !important;
        }

        div.stButton > button:hover {
            transform: translateY(-2px) !important;
            box-shadow: 0 6px 20px rgba(255, 46, 147, 0.6) !important;
            background: linear-gradient(135deg, #FF147B 0%, #FF7631 100%) !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def emergency_badge():
    """Red EMERGENCY label shown above urgent requests."""
    st.markdown('<span style="background:#FF1F1F;color:#FFFFFF;padding:4px 12px;border-radius:6px;font-weight:bold;">&#128680; EMERGENCY</span>', unsafe_allow_html=True)


# ---- pagination: show PAGE_SIZE items at a time ----
def paginate(items, key, signature):
    total_pages = max(1, math.ceil(len(items) / PAGE_SIZE))
    if st.session_state.get(f"{key}_sig") != signature:      # filters changed -> back to page 1
        st.session_state[f"{key}_sig"] = signature
        st.session_state[f"{key}_page"] = 1
    page = min(max(st.session_state.get(f"{key}_page", 1), 1), total_pages)
    st.session_state[f"{key}_page"] = page
    start = (page - 1) * PAGE_SIZE
    return items[start:start + PAGE_SIZE], page, total_pages

def pager(key, page, total_pages):
    if total_pages <= 1:
        return
    c1, c2, c3 = st.columns([1, 1, 1])
    with c1:
        if st.button("Previous", key=f"{key}_prev", disabled=page <= 1):
            st.session_state[f"{key}_page"] = page - 1
            st.rerun()
    with c2:
        st.write(f"Page {page} of {total_pages}")
    with c3:
        if st.button("Next", key=f"{key}_next", disabled=page >= total_pages):
            st.session_state[f"{key}_page"] = page + 1
            st.rerun()

# ---- the medical history form (used at first login and in My Profile) ----
def medical_history_form(user_id, existing, key, button_label, success_message):
    previous = [c.strip() for c in existing[0].split(",")] if existing and existing[0] else []
    previous = [c for c in previous if c in MEDICAL_CONDITIONS]
    conditions = st.multiselect("Existing medical conditions (choose 'None' if you have none)", MEDICAL_CONDITIONS, default=previous, key=f"{key}_cond")
    other_details = st.text_area("Details of any condition marked 'Other' (optional)", value=(existing[1] or "") if existing else "", key=f"{key}_other")
    medications = st.text_input("Current medications (write 'None' if you take none)", value=(existing[2] or "") if existing else "", key=f"{key}_meds")
    allergies = st.text_input("Allergies (write 'None' if you have none)", value=(existing[3] or "") if existing else "", key=f"{key}_allergy")
    recent_procedure = st.selectbox("Surgery, blood transfusion, tattoo or piercing in the last 6 months?", ["No", "Yes"],
                                    index=1 if existing and existing[4] == "Yes" else 0, key=f"{key}_recent")
    if st.button(button_label, key=f"{key}_save"):
        if not (conditions and medications.strip() and allergies.strip()):
            st.warning("Please fill in all required fields.")
        elif "None" in conditions and len(conditions) > 1:
            st.error("You cannot choose 'None' together with other conditions.")
        elif "Other" in conditions and not other_details.strip():
            st.error("Please give details for the condition marked 'Other'.")
        else:
            save_medical_history(user_id, conditions, other_details.strip(), medications.strip(), allergies.strip(), recent_procedure)
            st.session_state.flash = success_message
            st.rerun()
