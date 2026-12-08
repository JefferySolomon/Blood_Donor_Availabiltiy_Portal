
import re
from datetime import date

import streamlit as st

from database import (
    BLOOD_GROUPS,
    COMPATIBLE_DONORS,
    add_response,
    admin_delete_request,
    cancel_donor,
    change_password,
    check_password_for_user,
    clear_failed_attempts,
    delete_account,
    delete_request,
    donor_registration,
    expire_old_requests,
    get_active_requests,
    get_all_requests,
    get_all_users,
    get_cancelled_requests,
    get_donor_rows,
    get_lock_minutes,
    get_medical_history,
    get_my_blood_group,
    get_my_eligibility,
    get_my_response_ids,
    get_responses,
    get_stats,
    has_medical_history,
    init_db,
    is_already_donor,
    login_user,
    record_donation,
    record_failed_attempt,
    register_user,
    request_donor,
    update_donor_details,
    update_profile,
    update_request_date,
)
from frontend import apply_theme, emergency_badge, medical_history_form, pager, paginate

st.set_page_config(page_title="Blood Donor Portal", page_icon="🩸", layout="wide")   # must be the first Streamlit call
apply_theme()

init_db()                 # creates the tables / admin account on first run
expire_old_requests()     # auto-cancels requests whose required-by date has passed (runs on every page load)

# ---- validation helpers ----
def is_valid_email(email):
    return re.match(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$", email) is not None

def validate_password(password):
    if len(password) < 8:
        return "Password must be at least 8 characters long."
    if not re.search(r"[A-Z]", password):
        return "Password must contain at least one uppercase letter."
    if not re.search(r"[a-z]", password):
        return "Password must contain at least one lowercase letter."
    if not re.search(r"\d", password):
        return "Password must contain at least one digit."
    if not re.search(r"[^A-Za-z0-9]", password):
        return "Password must contain at least one special character."
    return None

def logout():
    st.session_state.logged_in = False
    st.session_state.user = None
    st.rerun()

st.title("Blood Donor & Emergency Blood Availability Portal")

if 'logged_in' not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.user = None
if not st.session_state.logged_in:
    menu = st.sidebar.selectbox("Menu", ["Login", "Register"])

    if menu == "Register":
        st.subheader("Create New Account")
        name = st.text_input("Full Name")
        email = st.text_input("Email")
        phone = st.text_input("Phone Number")
        password = st.text_input("Password", type="password", placeholder="Min 8 characters: 1 uppercase, 1 lowercase, 1 digit, 1 special symbol")
        confirm_password = st.text_input("Confirm Password", type="password")
        user_type = st.selectbox("Register As", ["Individual", "Hospital/Organization"])
        if user_type == "Individual":
            st.info("You are registering as an individual donor or acceptor.")
            role = st.selectbox("Select your role", ["Donor", "Acceptor", "Both"])
        else:
            role = "Acceptor"
            st.info("Hospitals/Organizations are registered as Acceptors by default.")

        reg_blood_group = None
        reg_age = None
        if role in ("Donor", "Both"):
            reg_blood_group = st.selectbox("Your Blood Group", BLOOD_GROUPS)
            reg_age = st.number_input("Your Age", min_value=18, max_value=65)
        city = st.text_input("City")

        if st.button("Register"):
            if name and email and phone and password and confirm_password and city:
                if not is_valid_email(email):
                    st.error("Please enter a valid email address.")
                elif validate_password(password):
                    st.error(validate_password(password))
                elif password != confirm_password:
                    st.error("Passwords do not match.")
                else:
                    success = register_user(name, email, phone, password, user_type, city, role, reg_blood_group, reg_age)
                    if success:
                        st.success("Registration successful! Please login.")
                    else:
                        st.error("Email already registered.")
            else:
                st.warning("Please fill all fields.")

    elif menu == "Login":
        st.subheader("Login")
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")

        if st.button("Login"):
            locked_for = get_lock_minutes(email)
            if locked_for:
                st.error(f"Too many failed attempts. Please try again in about {locked_for} minute(s).")
            else:
                user = login_user(email, password)
                if user:
                    clear_failed_attempts(email)
                    st.session_state.logged_in = True
                    st.session_state.user = {
                        "id": user[0],
                        "name": user[1],
                        "email": user[2],
                        "phone": user[3],
                        "user_type": user[4],
                        "city": user[5],
                        "role": user[6] or "Both",
                        "blood_group": user[7],
                        "age": user[8]
                    }
                    st.success(f"Welcome {user[1]}!")
                    st.rerun()
                else:
                    record_failed_attempt(email)
                    locked_for = get_lock_minutes(email)
                    if locked_for:
                        st.error(f"Too many failed attempts. Please try again in about {locked_for} minute(s).")
                    else:
                        st.error("Invalid Email or Password")

if st.session_state.logged_in:
    st.sidebar.success(f"Logged in as: {st.session_state.user['name']}")
    st.sidebar.write(f"Type: {st.session_state.user['user_type']}")

    current_user = st.session_state.user
    uid = current_user["id"]
    is_admin = current_user["role"] == "Admin"

    # Medical history is compulsory for every user (except the admin): nothing else is shown until it is filled in
    if not is_admin and not has_medical_history(uid):
        st.header("Medical History")
        st.warning("Please fill in your medical history to continue. It is required for every user.")
        medical_history_form(uid, None, "mh_gate", "Save Medical History", "Medical history saved.")
        if st.sidebar.button("Logout"):
            logout()
        st.stop()

    st.header(f"Welcome, {current_user['name']}")
    st.write("You have been successfully logged in.")

    # Horizontal page navigation: each selection displays one page below.
    if is_admin:
        nav_labels = ["📊 Dashboard", "👥 Manage Users", "🩸 Manage Requests", "👤 My Profile"]
        nav_map = {
            "📊 Dashboard": "Dashboard",
            "👥 Manage Users": "Manage Users",
            "🩸 Manage Requests": "Manage Requests",
            "👤 My Profile": "My Profile",
        }
    else:
        nav_labels = ["🔎 Find Donors", "🩸 Blood Requests", "📊 Dashboard", "👤 My Profile"]
        nav_map = {
            "🔎 Find Donors": "View Donors",
            "🩸 Blood Requests": "View Blood Requests",
            "📊 Dashboard": "Dashboard",
            "👤 My Profile": "My Profile",
        }

    default_label = st.session_state.get("main_navigation", nav_labels[0])
    if default_label not in nav_labels:
        default_label = nav_labels[0]
    selected_label = st.radio(
        "Main navigation",
        nav_labels,
        index=nav_labels.index(default_label),
        horizontal=True,
        label_visibility="collapsed",
        key="main_navigation",
    )
    user_action = nav_map[selected_label]

    if "flash" in st.session_state:
        st.success(st.session_state.pop("flash"))

    # ---------------- DASHBOARD ----------------
    if user_action == "Dashboard":
        import pandas as pd
        st.subheader("Your Portal at a Glance")
        st.caption("A live overview of donor availability and blood requests.")
        stats = get_stats()
        metric_cols = st.columns(4 if is_admin else 3)
        metric_cols[0].metric("Registered donors", stats["donors"])
        metric_cols[1].metric("Active requests", stats["active"])
        metric_cols[2].metric("Emergency requests", stats["emergency"])
        if is_admin:
            metric_cols[3].metric("Registered users", stats["users"])
        st.markdown("### Activity overview")
        c4, c5 = st.columns(2)
        c4.metric("Donor responses", stats["responses"])
        c5.metric("Blood groups tracked", len(BLOOD_GROUPS))
        chart1, chart2 = st.columns(2)
        with chart1:
            st.markdown("#### Donors by blood group")
            st.bar_chart(pd.DataFrame({"Donors": [stats["donors_by_group"].get(g, 0) for g in BLOOD_GROUPS]}, index=BLOOD_GROUPS), use_container_width=True)
        with chart2:
            st.markdown("#### Active requests by blood group")
            st.bar_chart(pd.DataFrame({"Requests": [stats["requests_by_group"].get(g, 0) for g in BLOOD_GROUPS]}, index=BLOOD_GROUPS), use_container_width=True)

    # ---------------- VIEW DONORS ----------------
    elif user_action == "View Donors":
        st.subheader("List of Donors")

        # One-click "become a donor" for Donor / Both roles
        if current_user["role"] in ("Donor", "Both"):
            if is_already_donor(uid):
                st.info("You are already listed as a donor.")
                reasons, next_date, medical = get_my_eligibility(uid)
                if reasons:
                    st.warning("You are currently not eligible to donate because of " + "; ".join(reasons) + ". This is a basic screening - please confirm with a doctor or blood bank.")
                else:
                    st.success("You are currently eligible to donate (basic screening - the final decision is made by a doctor or blood bank).")
                with st.expander("Record a donation"):
                    donated_on = st.date_input("Date of your donation", value=date.today(), max_value=date.today(), key="donation_date")
                    if st.button("Save Donation", key="save_donation"):
                        record_donation(uid, donated_on)
                        st.session_state.flash = "Donation recorded."
                        st.rerun()
                if st.button("Cancel as Donor"):
                    cancel_donor(uid)
                    st.session_state.flash = "You have been removed from the donor list."
                    st.rerun()
            else:
                donor_blood_group = current_user["blood_group"]
                donor_age = current_user["age"]
                if not donor_blood_group:
                    donor_blood_group = st.selectbox("Your Blood Group", BLOOD_GROUPS)
                if not donor_age:
                    donor_age = st.number_input("Your Age", min_value=18, max_value=65)
                if st.button("Add Me as Donor"):
                    success = donor_registration(uid, donor_age, donor_blood_group)
                    if success:
                        st.session_state.flash = "You have been added as a donor!"
                        st.rerun()
                    else:
                        st.error("Error in donor registration. Please try again.")
            st.divider()

        # Search and filter
        f1, f2 = st.columns(2)
        with f1:
            f_group = st.selectbox("Blood group needed", ["All"] + BLOOD_GROUPS, key="df_group")
        with f2:
            f_city = st.text_input("City contains", key="df_city")
        f_compat = st.checkbox("Include compatible donors (e.g. O- and O+ for an A+ patient)", key="df_compat")
        f_eligible = st.checkbox("Show only eligible donors", value=True, key="df_eligible")

        donors = get_donor_rows()
        if f_group != "All":
            allowed = COMPATIBLE_DONORS[f_group] if f_compat else [f_group]
            donors = [d for d in donors if d["blood_group"] in allowed]
        if f_city.strip():
            donors = [d for d in donors if f_city.strip().lower() in d["city"].lower()]
        if f_eligible:
            donors = [d for d in donors if d["eligible"]]

        page_items, page, total_pages = paginate(donors, "donors", (f_group, f_compat, f_city.strip().lower(), f_eligible))
        st.caption(f"{len(donors)} donor(s) match your filters.")
        if page_items:
            for d in page_items:
                if d["eligible"]:
                    status = "Eligible"
                    status_color = "#15803d"
                elif d["next_date"] and not d["medical"]:
                    status = f"Available after {d['next_date'].isoformat()}"
                    status_color = "#b45309"
                else:
                    status = "Currently unavailable"
                    status_color = "#b91c1c"
                with st.container(border=True):
                    left, middle, right = st.columns([1.15, 2.3, 1.25])
                    with left:
                        st.markdown(
                            f"<div style='background:#fff1f2;border:1px solid #fecdd3;border-radius:14px;"
                            f"padding:13px;text-align:center;'><div style='font-size:27px;font-weight:850;"
                            f"color:#b91c1c;'>{d['blood_group']}</div><div style='font-size:11px;"
                            f"font-weight:700;color:#9f1239;'>BLOOD GROUP</div></div>",
                            unsafe_allow_html=True,
                        )
                    with middle:
                        st.markdown(f"**{d['name']}**")
                        st.caption(f"📍 {d['city'] or 'City not provided'}  ·  Age: {d['age'] if d['age'] is not None else 'N/A'}")
                        st.write(f"✉️ {d['email']}")
                        st.write(f"☎️ {d['phone']}")
                    with right:
                        st.markdown(
                            f"<div style='padding:7px 10px;border-radius:9px;background:#f8fafc;"
                            f"color:{status_color};font-size:13px;font-weight:750;text-align:center;'>"
                            f"{status}</div>",
                            unsafe_allow_html=True,
                        )
            pager("donors", page, total_pages)
        else:
            st.info("No donors found.")

    # ---------------- VIEW BLOOD REQUESTS ----------------
    elif user_action == "View Blood Requests":
        st.subheader("List of Blood Requests")

        # "Add Request" for Acceptor / Both roles (hospitals are always Acceptors)
        if current_user["role"] in ("Acceptor", "Both"):
            if st.button("Add Request"):
                st.session_state.show_request_form = True

            if st.session_state.get("show_request_form"):
                st.subheader("Request Blood")
                blood_group_request=st.selectbox("Required Blood Group",BLOOD_GROUPS)
                age_request=st.number_input("Age of the Person",min_value=1,max_value=120)
                location=st.text_area("Location")
                phone_request=st.text_input("Contact Number")
                required_by=st.date_input("Blood Required By",value=date.today(),min_value=date.today())
                is_emergency=st.checkbox("This is an emergency")
                if st.button("Submit Request"):
                    if blood_group_request and age_request and location and phone_request:
                        success=request_donor(uid,blood_group_request,age_request,location,phone_request,is_emergency,required_by)
                        if success:
                            st.session_state.show_request_form = False
                            st.session_state.flash = "Blood request submitted successfully!"
                            st.rerun()
                        else:
                            st.error("Error in submitting request. Please try again.")
                    else:
                        st.warning("Please fill all fields.")
            st.divider()

        # Filters
        r1, r2, r3 = st.columns(3)
        with r1:
            rf_group = st.selectbox("Blood group", ["All"] + BLOOD_GROUPS, key="rf_group")
        with r2:
            rf_loc = st.text_input("Location / city contains", key="rf_loc")
        with r3:
            rf_emerg = st.checkbox("Emergency only", key="rf_emerg")

        # Emergencies first, then by nearest required-by date
        requests = [r for r in get_active_requests()
                    if (rf_group == "All" or r[2] == rf_group)
                    and (not rf_loc.strip() or rf_loc.strip().lower() in (r[4] or "").lower())
                    and (not rf_emerg or r[6])]
        page_items, page, total_pages = paginate(requests, "requests", (rf_group, rf_loc.strip().lower(), rf_emerg))

        can_donate = current_user["role"] in ("Donor", "Both")
        my_responses = get_my_response_ids(uid) if can_donate else set()
        my_group = get_my_blood_group(uid) if can_donate else None
        my_reasons = get_my_eligibility(uid)[0] if can_donate else []
        donor_rows = get_donor_rows() if any(r[1] == uid for r in page_items) else []

        if page_items:
            for req in page_items:
                rid, owner_id, bg, age, loc, phone, emergency, req_by = req
                age_text = age if age is not None else "N/A"
                with st.container(border=True):
                    top_left, top_right = st.columns([3, 1])
                    with top_left:
                        st.markdown(f"### {bg}  ·  Blood needed")
                        st.caption(f"Request #{rid}  |  Patient age: {age_text}")
                    with top_right:
                        if emergency:
                            emergency_badge()
                        else:
                            st.markdown(
                                "<div style='text-align:center;background:#ecfdf5;color:#047857;"
                                "padding:6px 10px;border-radius:999px;font-weight:750;font-size:12px;'>"
                                "STANDARD REQUEST</div>",
                                unsafe_allow_html=True,
                            )
                    detail_cols = st.columns(3)
                    detail_cols[0].markdown("**📍 Location**")
                    detail_cols[0].write(loc or "Not provided")
                    detail_cols[1].markdown("**📅 Required by**")
                    detail_cols[1].write(req_by or "N/A")
                    detail_cols[2].markdown("**☎️ Contact**")
                    detail_cols[2].write(phone or "Not provided")

                # Donors can offer to donate
                if can_donate and owner_id != uid:
                    if rid in my_responses:
                        st.success("You have offered to donate. The requester can see your contact details.")
                    elif my_reasons:
                        st.info("You are not eligible to donate right now, so the donate button is hidden.")
                    elif my_group and my_group not in COMPATIBLE_DONORS.get(bg, []):
                        st.info(f"Your blood group ({my_group}) cannot donate to {bg}.")
                    elif st.button("I Can Donate", key=f"donate_{rid}"):
                        add_response(rid, uid)
                        st.session_state.flash = "Thank you! The requester can now see your details and contact you."
                        st.rerun()

                # Only the person who posted the request can manage it
                if owner_id == uid:
                    with st.expander("Manage this request"):
                        responses = get_responses(rid)
                        st.markdown("#### 🤝 Willing Donors")
                        st.caption(f"{len(responses)} donor(s) have offered to help with this request.")
                        if responses:
                            import pandas as pd
                            willing_table = pd.DataFrame(
                                [
                                    {
                                        "Name": r[0] or "N/A",
                                        "Blood Group": r[4] or "N/A",
                                        "City": r[3] or "N/A",
                                        "Phone": r[2] or "N/A",
                                        "Email": r[1] or "N/A",
                                        "Offered On": r[5] or "N/A",
                                    }
                                    for r in responses
                                ]
                            )
                            st.dataframe(willing_table, use_container_width=True, hide_index=True)
                        else:
                            st.info("No donors have offered yet. You can also review the compatible donors below.")

                        willing_emails = {r[1] for r in responses}
                        compatible = [d for d in donor_rows
                                      if d["eligible"] and d["id"] != uid and d["email"] not in willing_emails
                                      and d["blood_group"] in COMPATIBLE_DONORS.get(bg, [])]
                        # donors whose city appears in the request location come first
                        compatible.sort(key=lambda d: not (d["city"] and d["city"].lower() in (loc or "").lower()))

                        st.markdown("#### 🩸 Compatible Donors")
                        st.caption(f"{len(compatible)} eligible compatible donor(s) are available to contact. Showing up to 5.")
                        if compatible:
                            compatible_table = pd.DataFrame(
                                [
                                    {
                                        "Name": d["name"] or "N/A",
                                        "Blood Group": d["blood_group"] or "N/A",
                                        "City": d["city"] or "N/A",
                                        "Phone": d["phone"] or "N/A",
                                        "Location Match": "Same city / location" if d["city"] and d["city"].lower() in (loc or "").lower() else "Other location",
                                    }
                                    for d in compatible[:5]
                                ]
                            )
                            st.dataframe(compatible_table, use_container_width=True, hide_index=True)
                            if len(compatible) > 5:
                                st.caption("Showing the first 5. Use Find Donors to browse more compatible donors.")
                        else:
                            st.info("No additional eligible compatible donors were found for this request.")

                        default_date = max(date.fromisoformat(req_by), date.today()) if req_by else date.today()
                        new_date = st.date_input("Change required-by date", value=default_date, min_value=date.today(), key=f"date_{rid}")
                        if st.button("Update Date", key=f"upd_{rid}"):
                            update_request_date(rid, uid, new_date)
                            st.session_state.flash = "Request date updated."
                            st.rerun()
                        if st.button("Delete Request", key=f"del_{rid}"):
                            delete_request(rid, uid)
                            st.session_state.flash = "Request deleted."
                            st.rerun()
                st.divider()
            pager("requests", page, total_pages)
        else:
            st.info("No blood requests found.")

        # Requests that passed their date and were auto-cancelled
        cancelled = get_cancelled_requests(uid)
        if cancelled:
            with st.expander(f"My expired / cancelled requests ({len(cancelled)})"):
                for c in cancelled:
                    st.write(f"Blood Group: {c[1]}\n\nLocation: {c[2]}\n\nWas required by: {c[3]}")
                    new_date = st.date_input("Set a new date to re-activate", value=date.today(), min_value=date.today(), key=f"rdate_{c[0]}")
                    if st.button("Re-activate Request", key=f"react_{c[0]}"):
                        update_request_date(c[0], uid, new_date)
                        st.session_state.flash = "Request re-activated."
                        st.rerun()
                    if st.button("Delete Request", key=f"cdel_{c[0]}"):
                        delete_request(c[0], uid)
                        st.session_state.flash = "Request deleted."
                        st.rerun()
                    st.divider()

    # ---------------- ADMIN: MANAGE USERS ----------------
    elif user_action == "Manage Users" and is_admin:
        st.subheader("All Users")
        users = get_all_users()
        page_items, page, total_pages = paginate(users, "adm_users", len(users))
        if page_items:
            for u in page_items:
                with st.container(border=True):
                    user_main, user_meta = st.columns([2, 1])
                    with user_main:
                        st.markdown(f"**{u[1]}**")
                        st.caption(f"✉️ {u[2]}  ·  ☎️ {u[3]}")
                        st.write(f"📍 {u[4] or 'City not provided'}")
                    with user_meta:
                        st.markdown(f"**{u[5]}**")
                        st.caption(f"Role: {u[6]}")
                if st.session_state.get("pending_user_delete") == u[0]:
                    st.warning(f"Delete {u[1]} and all their donor entries, requests and responses?")
                    if st.button("Yes, delete this user", key=f"yes_{u[0]}"):
                        delete_account(u[0])
                        st.session_state.pending_user_delete = None
                        st.session_state.flash = "User deleted."
                        st.rerun()
                    if st.button("Cancel", key=f"no_{u[0]}"):
                        st.session_state.pending_user_delete = None
                        st.rerun()
                elif st.button("Delete User", key=f"adu_{u[0]}"):
                    st.session_state.pending_user_delete = u[0]
                    st.rerun()
                st.divider()
            pager("adm_users", page, total_pages)
        else:
            st.info("No users yet.")

    # ---------------- ADMIN: MANAGE REQUESTS ----------------
    elif user_action == "Manage Requests" and is_admin:
        st.subheader("All Requests")
        all_reqs = get_all_requests()
        page_items, page, total_pages = paginate(all_reqs, "adm_reqs", len(all_reqs))
        if page_items:
            for r in page_items:
                with st.container(border=True):
                    admin_top, admin_status = st.columns([3, 1])
                    with admin_top:
                        st.markdown(f"### {r[2]}  ·  {r[1]}")
                        st.caption(f"Request #{r[0]}  |  📍 {r[3] or 'Location not provided'}")
                    with admin_status:
                        if r[5]:
                            emergency_badge()
                        st.markdown(f"**Status:** {r[7]}")
                    info_cols = st.columns(2)
                    info_cols[0].write(f"☎️ {r[4] or 'No contact'}")
                    info_cols[1].write(f"📅 Required by: {r[6] or 'N/A'}")
                if st.button("Delete Request", key=f"adr_{r[0]}"):
                    admin_delete_request(r[0])
                    st.session_state.flash = "Request deleted."
                    st.rerun()
                st.divider()
            pager("adm_reqs", page, total_pages)
        else:
            st.info("No requests found.")

    # ---------------- MY PROFILE ----------------
    elif user_action == "My Profile":
        st.subheader("My Profile")

        if not is_admin:
            st.write("Edit your details")
            p_name = st.text_input("Full Name", value=current_user["name"] or "", key="prof_name")
            st.text_input("Email (cannot be changed)", value=current_user["email"], disabled=True, key="prof_email")
            p_phone = st.text_input("Phone Number", value=current_user["phone"] or "", key="prof_phone")
            p_city = st.text_input("City", value=current_user["city"] or "", key="prof_city")
            p_group, p_age = None, None
            if current_user["role"] in ("Donor", "Both"):
                bg_index = BLOOD_GROUPS.index(current_user["blood_group"]) if current_user["blood_group"] in BLOOD_GROUPS else 0
                p_group = st.selectbox("Blood Group", BLOOD_GROUPS, index=bg_index, key="prof_group")
                p_age = st.number_input("Age", min_value=18, max_value=65, value=int(current_user["age"]) if current_user["age"] else 18, key="prof_age")
            if st.button("Save Profile"):
                if p_name.strip() and p_phone.strip() and p_city.strip():
                    update_profile(uid, p_name.strip(), p_phone.strip(), p_city.strip())
                    st.session_state.user.update({"name": p_name.strip(), "phone": p_phone.strip(), "city": p_city.strip()})
                    if p_group:
                        update_donor_details(uid, p_group, int(p_age))
                        st.session_state.user.update({"blood_group": p_group, "age": int(p_age)})
                    st.session_state.flash = "Profile updated."
                    st.rerun()
                else:
                    st.warning("Name, phone and city cannot be empty.")
            st.divider()

            with st.expander("Medical history"):
                medical_history_form(uid, get_medical_history(uid), "mh_edit", "Update Medical History", "Medical history updated.")

        with st.expander("Change password"):
            old_pw = st.text_input("Current Password", type="password", key="cp_old")
            new_pw = st.text_input("New Password", type="password", key="cp_new", placeholder="Min 8 characters: 1 uppercase, 1 lowercase, 1 digit, 1 special symbol")
            new_pw2 = st.text_input("Confirm New Password", type="password", key="cp_new2")
            if st.button("Change Password"):
                if not (old_pw and new_pw and new_pw2):
                    st.warning("Please fill all fields.")
                elif validate_password(new_pw):
                    st.error(validate_password(new_pw))
                elif new_pw != new_pw2:
                    st.error("New passwords do not match.")
                elif change_password(uid, old_pw, new_pw):
                    st.session_state.flash = "Password changed."
                    st.rerun()
                else:
                    st.error("Current password is incorrect.")

        if not is_admin:
            with st.expander("Delete my account"):
                st.warning("This permanently deletes your account, donor entry, medical history, requests and responses.")
                del_pw = st.text_input("Enter your password to confirm", type="password", key="del_pw")
                del_ok = st.checkbox("I understand this cannot be undone", key="del_ok")
                if st.button("Delete My Account"):
                    if not del_ok:
                        st.warning("Please tick the confirmation box.")
                    elif not check_password_for_user(uid, del_pw):
                        st.error("Incorrect password.")
                    else:
                        delete_account(uid)
                        logout()

    if st.sidebar.button("Logout"):
        logout()
