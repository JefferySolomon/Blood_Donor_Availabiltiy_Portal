"""
frontend.py - how the app looks: the theme (background image + CSS) and the reusable
interface pieces (hero banner, cards, tables, badges, pagination controls, medical-history form).

Only the LOOK lives here. All database logic stays in database.py / app.py.
"""
import base64
import html
import math
from pathlib import Path

import streamlit as st

from database import MEDICAL_CONDITIONS, save_medical_history

BACKGROUND_IMAGE = Path(__file__).resolve().parent / "assets" / "background.png"
PAGE_SIZE = 10                # items per page in the lists


def get_img_as_base64(file):
    with open(file, "rb") as f:
        return base64.b64encode(f.read()).decode()


# =====================================================================================
#  THEME
# =====================================================================================
_BASE_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600;700&display=swap');

:root{
    --red:#FF3D5A; --orange:#FF8A5B; --cyan:#27E6FF; --green:#2EE59D; --amber:#FFC24B;
    --panel:rgba(13,20,38,.74); --panel-2:rgba(255,255,255,.05);
    --line:rgba(255,255,255,.12); --text:#EAF2FF; --muted:#9FB3CC;
}

.stApp{
    BACKGROUND_RULE
    background-size: cover;
    background-position: center;
    background-repeat: no-repeat;
    background-attachment: fixed;
    font-family:'Poppins','Helvetica Neue',Arial,sans-serif;
    color: var(--text);
}
.block-container{ max-width: 1200px; padding-top: 2.2rem; padding-bottom: 4rem; }
header[data-testid="stHeader"]{ background: transparent !important; }

/* ---------- text ---------- */
.stMarkdown, .stMarkdown p, .stMarkdown li, .stCaption, [data-testid="stCaptionContainer"]{ color: var(--text) !important; }
[data-testid="stCaptionContainer"]{ color: var(--muted) !important; }
[data-testid="stWidgetLabel"] p, [data-testid="stWidgetLabel"] label,
[data-testid="stCheckbox"] label, [data-testid="stCheckbox"] p{ color: var(--text) !important; font-weight: 500; }
h1,h2,h3,h4{ color:#FFFFFF !important; font-family:'Poppins','Helvetica Neue',Arial,sans-serif !important; letter-spacing:.2px; }
[data-testid="stSubheader"], h3{ font-weight:600 !important; }

/* ---------- hero / banners ---------- */
.hero{
    text-align:center; padding: 34px 20px 28px; margin-bottom: 22px;
    border-radius: 22px; border:1px solid var(--line);
    background: linear-gradient(135deg, rgba(255,61,90,.22), rgba(39,230,255,.12) 60%, rgba(13,20,38,.7));
    backdrop-filter: blur(10px);
    box-shadow: 0 10px 40px rgba(0,0,0,.35);
}
.hero .drop{ font-size:44px; filter: drop-shadow(0 0 14px rgba(255,61,90,.8)); }
.hero h1{ margin:6px 0 6px; font-size:32px; font-weight:700; color:#fff !important;
          text-shadow:0 0 18px rgba(255,61,90,.55); padding:0; }
.hero p{ margin:0; color:var(--muted) !important; font-size:15px; }

.welcome{
    display:flex; align-items:center; justify-content:space-between; gap:12px; flex-wrap:wrap;
    padding:16px 22px; margin-bottom:16px; border-radius:16px;
    background: var(--panel); border:1px solid var(--line); backdrop-filter: blur(8px);
}
.welcome .w-name{ font-size:20px; font-weight:600; color:#fff; }
.welcome .w-sub{ color:var(--muted); font-size:13px; }
.welcome .w-tags span{ margin-left:6px; }

.section-title{ margin: 6px 0 14px; }
.section-title .t{ font-size:22px; font-weight:600; color:#fff; }
.section-title .s{ font-size:13px; color:var(--muted); margin-top:2px; }
.section-title .bar{ width:46px; height:4px; border-radius:4px; margin-top:8px;
                     background:linear-gradient(90deg,var(--red),var(--orange)); }

/* ---------- tabs ---------- */
div[data-baseweb="tab-list"]{
    gap:6px; background: var(--panel); padding:6px; border-radius:14px;
    border:1px solid var(--line); backdrop-filter: blur(8px); margin-bottom: 14px;
}
button[data-baseweb="tab"]{
    background: transparent !important; border-radius:10px !important; padding:10px 20px !important;
    color: var(--muted) !important; font-weight:600 !important; height:auto !important;
}
button[data-baseweb="tab"] p{ color: inherit !important; margin:0; font-weight:600; }
button[data-baseweb="tab"]:hover{ color:#fff !important; background: rgba(255,255,255,.07) !important; }
button[data-baseweb="tab"][aria-selected="true"]{
    background: linear-gradient(135deg, var(--red), var(--orange)) !important; color:#fff !important;
    box-shadow: 0 4px 16px rgba(255,61,90,.45);
}
div[data-baseweb="tab-highlight"], div[data-baseweb="tab-border"]{ display:none !important; }

/* ---------- cards (st.container(border=True)) ---------- */
div[data-testid="stVerticalBlockBorderWrapper"]:has(> div > div[data-testid="stElementContainer"]:first-child .card-marker),
div[data-testid="stVerticalBlockBorderWrapper"]:has(> div > div.element-container:first-child .card-marker){
    background: var(--panel) !important; border:1px solid var(--line) !important;
    border-radius:16px !important; backdrop-filter: blur(8px);
    box-shadow: 0 6px 24px rgba(0,0,0,.28); padding: 6px 8px;
}
div[data-testid="stElementContainer"]:has(.card-marker), div.element-container:has(.card-marker){
    display:none;
}

/* ---------- inputs ---------- */
[data-testid="stTextInput"] > div, [data-testid="stNumberInput"] > div,
[data-testid="stSelectbox"] > div, [data-testid="stTextArea"] > div,
[data-testid="stDateInput"] > div,
div[data-baseweb="input"], div[data-baseweb="select"], div[data-baseweb="textarea"]{
    background: rgba(255,255,255,.08) !important;
    border: 1px solid rgba(255,255,255,.18) !important;
    border-radius: 10px !important;
}
[data-testid="stTextInput"] > div:focus-within, [data-testid="stNumberInput"] > div:focus-within,
[data-testid="stSelectbox"] > div:focus-within, [data-testid="stTextArea"] > div:focus-within,
[data-testid="stDateInput"] > div:focus-within,
div[data-baseweb="input"]:focus-within, div[data-baseweb="select"]:focus-within, div[data-baseweb="textarea"]:focus-within{
    border: 1px solid var(--cyan) !important; box-shadow: 0 0 0 3px rgba(39,230,255,.2) !important;
}
div[data-baseweb="input"] *, div[data-baseweb="select"] *, div[data-baseweb="textarea"] *, input, textarea{
    color:#FFFFFF !important; font-size:15px !important;
    background-color: transparent !important; background: transparent !important;
    -webkit-text-fill-color:#FFFFFF !important;
}
div[data-testid="stTextInputRootElement"] button{ color: var(--cyan) !important; background: transparent !important; }
input::placeholder, textarea::placeholder{
    color: rgba(255,255,255,.45) !important; -webkit-text-fill-color: rgba(255,255,255,.45) !important;
}
div[data-baseweb="popover"], div[data-baseweb="menu"], ul[role="listbox"]{
    background-color:#0c1626 !important; border:1px solid rgba(39,230,255,.4) !important; border-radius:10px !important;
}
div[data-baseweb="popover"] li, ul[role="listbox"] li, [data-baseweb="menu"] li{
    color:#FFFFFF !important; background-color: transparent !important; font-size:15px !important;
}
div[data-baseweb="popover"] li:hover, ul[role="listbox"] li:hover, [data-baseweb="menu"] li:hover{
    background-color: rgba(39,230,255,.18) !important; color: var(--cyan) !important;
}

/* ---------- sidebar ---------- */
[data-testid="stSidebar"]{
    background: rgba(10,16,30,.88) !important; border-right:1px solid var(--line) !important;
    backdrop-filter: blur(12px) !important;
}
[data-testid="stSidebar"] *{ color: var(--text); }
.user-card{
    padding:16px; border-radius:14px; border:1px solid var(--line); margin-bottom:12px;
    background: linear-gradient(135deg, rgba(255,61,90,.2), rgba(39,230,255,.08));
}
.user-card .avatar{
    width:46px; height:46px; border-radius:50%; display:flex; align-items:center; justify-content:center;
    font-weight:700; font-size:20px; color:#fff; margin-bottom:10px;
    background: linear-gradient(135deg, var(--red), var(--orange));
    box-shadow: 0 0 14px rgba(255,61,90,.6);
}
.user-card .u-name{ font-weight:600; color:#fff; font-size:16px; }
.user-card .u-sub{ color:var(--muted); font-size:12px; margin-top:2px; }

/* ---------- buttons ---------- */
div.stButton > button{
    background: linear-gradient(135deg, var(--red) 0%, var(--orange) 100%) !important;
    color:#FFFFFF !important; font-weight:600 !important; font-size:14px !important;
    border-radius:10px !important; border:none !important; padding:9px 22px !important;
    box-shadow: 0 4px 14px rgba(255,61,90,.35) !important; transition: all .25s ease-in-out !important;
}
div.stButton > button:hover{ transform: translateY(-2px); box-shadow: 0 8px 22px rgba(255,61,90,.55) !important; }
div.stButton > button:disabled{ opacity:.35 !important; box-shadow:none !important; transform:none !important; }

/* ---------- metrics ---------- */
[data-testid="stMetric"]{
    background: var(--panel); border:1px solid var(--line); border-radius:16px;
    padding:16px 20px; backdrop-filter: blur(8px); border-left:4px solid var(--red);
}
[data-testid="stMetricLabel"], [data-testid="stMetricLabel"] p{ color: var(--muted) !important; }
[data-testid="stMetricValue"]{ color:#fff !important; font-weight:700 !important; }

/* ---------- expanders ---------- */
[data-testid="stExpander"]{
    background: var(--panel-2); border:1px solid var(--line) !important; border-radius:12px !important;
}
[data-testid="stExpander"] summary, [data-testid="stExpander"] summary p{ color:#fff !important; font-weight:500; }

/* ---------- alerts ---------- */
[data-testid="stAlert"]{ border-radius:12px !important; }

hr{ border-color: var(--line) !important; }

/* ---------- badges & pills ---------- */
.pill{
    display:inline-block; padding:3px 12px; border-radius:999px; font-weight:700; font-size:13px; color:#fff;
    background: linear-gradient(135deg, var(--red), #c2183a); box-shadow:0 0 10px rgba(255,61,90,.5);
}
.pill-lg{ font-size:20px; padding:6px 18px; }
.badge{ display:inline-block; padding:3px 10px; border-radius:8px; font-size:12px; font-weight:600; white-space:nowrap; }
.badge-ok  { background:rgba(46,229,157,.16); color:var(--green); border:1px solid rgba(46,229,157,.4); }
.badge-warn{ background:rgba(255,194,75,.14); color:var(--amber); border:1px solid rgba(255,194,75,.4); }
.badge-bad { background:rgba(255,61,90,.14);  color:#ff8099;      border:1px solid rgba(255,61,90,.4); }
.badge-info{ background:rgba(39,230,255,.12); color:var(--cyan);  border:1px solid rgba(39,230,255,.4); }
.badge-emergency{
    background:#FF1F1F; color:#fff; border:none; padding:4px 12px; border-radius:8px; font-weight:700;
    animation: pulse 1.6s infinite;
}
@keyframes pulse{ 0%{box-shadow:0 0 0 0 rgba(255,31,31,.6);} 70%{box-shadow:0 0 0 10px rgba(255,31,31,0);} 100%{box-shadow:0 0 0 0 rgba(255,31,31,0);} }

/* ---------- request cards ---------- */
.req-head{ display:flex; align-items:center; gap:12px; flex-wrap:wrap; margin-bottom:12px; }
.req-head .title{ color:var(--muted); font-size:13px; text-transform:uppercase; letter-spacing:1px; }
.kv-grid{ display:grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap:10px; margin-bottom:8px; }
.kv{ background: var(--panel-2); border:1px solid var(--line); border-radius:12px; padding:10px 14px; }
.kv .k{ display:block; font-size:11px; text-transform:uppercase; letter-spacing:1px; color:var(--muted); }
.kv .v{ display:block; font-size:15px; color:#fff; font-weight:500; margin-top:2px; word-break:break-word; }

/* ---------- tables ---------- */
.tbl-wrap{ overflow-x:auto; border-radius:14px; border:1px solid var(--line); background:var(--panel); backdrop-filter: blur(8px); padding:6px 10px 10px; }
table.tbl{ width:100%; border-collapse:separate; border-spacing:0 6px; font-size:14px; }
table.tbl th{
    text-align:left; font-size:11px; text-transform:uppercase; letter-spacing:1px; color:var(--muted);
    padding:10px 12px; font-weight:600; border-bottom:1px solid var(--line);
}
table.tbl td{ padding:11px 12px; color:var(--text); background:var(--panel-2); vertical-align:middle; }
table.tbl td:first-child{ border-radius:10px 0 0 10px; font-weight:600; color:#fff; }
table.tbl td:last-child { border-radius:0 10px 10px 0; }
table.tbl tr:hover td{ background: rgba(39,230,255,.09); }
.empty-row{ text-align:center; color:var(--muted); padding:18px; }

/* column based rows (used where each row has a button) */
.th{ font-size:11px; text-transform:uppercase; letter-spacing:1px; color:var(--muted); font-weight:600;
     padding:6px 4px; border-bottom:1px solid var(--line); }
.td{ font-size:14px; color:var(--text); padding:10px 4px 6px; word-break:break-word; }

.pager-text{ text-align:center; color:var(--muted); padding-top:8px; font-size:14px; }
</style>
"""


def apply_theme():
    """Injects the background image and the CSS. Call once, right after st.set_page_config."""
    if BACKGROUND_IMAGE.exists():            # the app still works if the image is missing
        rule = ('background-image: linear-gradient(rgba(6,10,22,.80), rgba(6,10,22,.88)), '
                'url("data:image/png;base64,PLACEHOLDER");').replace("PLACEHOLDER", get_img_as_base64(BACKGROUND_IMAGE))
    else:
        rule = "background-image: radial-gradient(circle at 15% 10%, #3a0f25 0%, #0b1220 45%, #060a16 100%);"
    st.markdown(_BASE_CSS.replace("BACKGROUND_RULE", rule), unsafe_allow_html=True)


# =====================================================================================
#  SMALL HTML HELPERS
# =====================================================================================
class Raw(str):
    """Marks a string as ready-made HTML (not escaped again)."""


def _e(value):
    """Escapes user data for safe display; empty values show a dash."""
    if value is None or value == "":
        return "&mdash;"
    return html.escape(str(value)).replace("\n", "<br>").replace("$", "&#36;")


def blood_pill(group):
    return Raw(f'<span class="pill">{_e(group)}</span>')


def badge(text, kind="info"):
    """kind: ok | warn | bad | info"""
    return Raw(f'<span class="badge badge-{kind}">{_e(text)}</span>')


def combine(*parts):
    """Joins several Raw/plain pieces into one Raw cell."""
    return Raw(" ".join(p if isinstance(p, Raw) else _e(p) for p in parts))


def _html(markup):
    st.markdown(markup, unsafe_allow_html=True)


# =====================================================================================
#  PAGE PIECES
# =====================================================================================
def hero(title, subtitle=""):
    sub = f"<p>{_e(subtitle)}</p>" if subtitle else ""
    _html(f'<div class="hero"><div class="drop">&#129720;</div><h1>{_e(title)}</h1>{sub}</div>')


def welcome_banner(name, user_type, role):
    _html('<div class="welcome"><div><div class="w-name">Welcome back, ' + _e(name) + '</div>'
          '<div class="w-sub">You have been successfully logged in.</div></div>'
          '<div class="w-tags"><span class="badge badge-info">' + _e(user_type) + '</span>'
          '<span class="badge badge-ok">' + _e(role) + '</span></div></div>')


def sidebar_user_card(name, user_type, role):
    initial = html.escape((name or "?")[:1].upper())
    st.sidebar.markdown(
        '<div class="user-card"><div class="avatar">' + initial + '</div>'
        '<div class="u-name">' + _e(name) + '</div>'
        '<div class="u-sub">' + _e(user_type) + ' &bull; ' + _e(role) + '</div></div>',
        unsafe_allow_html=True)


def section_title(title, subtitle=""):
    sub = f'<div class="s">{_e(subtitle)}</div>' if subtitle else ""
    _html(f'<div class="section-title"><div class="t">{_e(title)}</div>{sub}<div class="bar"></div></div>')


def card_marker():
    """Put as the FIRST thing inside st.container(border=True) to give it the glass-card look."""
    _html('<span class="card-marker"></span>')


def detail_grid(items):
    """items: list of (label, value) pairs shown as small tiles."""
    tiles = "".join(
        f'<div class="kv"><span class="k">{_e(k)}</span><span class="v">{v if isinstance(v, Raw) else _e(v)}</span></div>'
        for k, v in items)
    _html(f'<div class="kv-grid">{tiles}</div>')


def request_header(blood_group, emergency):
    flag = '<span class="badge-emergency">&#128680; EMERGENCY</span>' if emergency else ""
    _html(f'<div class="req-head"><span class="pill pill-lg">{_e(blood_group)}</span>'
          f'<span class="title">Blood request</span>{flag}</div>')


def html_table(headers, rows, empty_text="Nothing to show."):
    """Structured table. Each cell is plain text (auto-escaped) or Raw HTML (pills / badges)."""
    head = "".join(f"<th>{_e(h)}</th>" for h in headers)
    if rows:
        body = "".join(
            "<tr>" + "".join(f"<td>{c if isinstance(c, Raw) else _e(c)}</td>" for c in row) + "</tr>"
            for row in rows)
    else:
        body = f'<tr><td colspan="{len(headers)}" class="empty-row">{_e(empty_text)}</td></tr>'
    _html(f'<div class="tbl-wrap"><table class="tbl"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>')


def table_head(widths, labels):
    """Header row for column-based tables (used when each row needs a button)."""
    for col, label in zip(st.columns(widths), labels):
        col.markdown(f'<div class="th">{html.escape(label)}</div>', unsafe_allow_html=True)


def table_row(widths, values):
    """One row of a column-based table. Returns the columns so a button can go in the extra last one."""
    cols = st.columns(widths)
    for col, v in zip(cols, values):
        col.markdown(f'<div class="td">{v if isinstance(v, Raw) else _e(v)}</div>', unsafe_allow_html=True)
    return cols


def emergency_badge():
    """Red EMERGENCY label shown above urgent requests."""
    st.markdown('<span class="badge-emergency">&#128680; EMERGENCY</span>', unsafe_allow_html=True)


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
        st.markdown(f'<div class="pager-text">Page {page} of {total_pages}</div>', unsafe_allow_html=True)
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
