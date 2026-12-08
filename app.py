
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
from frontend import (
    apply_theme,
    badge,
    blood_pill,
    card_marker,
    combine,
    detail_grid,
    hero,
    html_table,
    medical_history_form,
    pager,
    paginate,
    request_header,
    section_title,
    sidebar_user_card,
    table_head,
    table_row,
    welcome_banner,
)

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

hero("Blood Donor & Emergency Blood Availability Portal",
     "Connecting blood donors with people who need blood - quickly and safely.")

if 'logged_in' not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.user = None
if not st.session_state.logged_in:
    _, auth_col, _ = st.columns([1, 2, 1])
    with auth_col:
        login_tab, register_tab = st.tabs(["🔐  Login", "📝  Register"])

        with register_tab:
            st.subheader("Create New Account")
            name = st.text_input("Full Name")
            email = st.text_input("Email", key="reg_email")
            phone = st.text_input("Phone Number")
            password = st.text_input("Password", type="password", key="reg_password", placeholder="Min 8 characters: 1 uppercase, 1 lowercase, 1 digit, 1 special symbol")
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

        with login_tab:
            st.subheader("Login")
            email = st.text_input("Email", key="login_email")
            password = st.text_input("Password", type="password", key="login_password")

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
    sidebar_user_card(st.session_state.user['name'], st.session_state.user['user_type'], st.session_state.user['role'] or "Both")

    current_user = st.session_state.user
    uid = current_user["id"]
    is_admin = current_user["role"] == "Admin"

    # Medical history is compulsory for every user (except the admin): nothing else is shown until it is filled in
    if not is_admin and not has_medical_history(uid):
        _, gate_col, _ = st.columns([1, 2, 1])
        with gate_col:
            section_title("Medical History", "Required for every user before you can continue")
            st.warning("Please fill in your medical history to continue. It is required for every user.")
            with st.container(border=True):
                card_marker()
                medical_history_form(uid, None, "mh_gate", "Save Medical History", "Medical history saved.")
        if st.sidebar.button("Logout"):
            logout()
        st.stop()

    welcome_banner(current_user['name'], current_user['user_type'], current_user['role'])

    if is_admin:
        nav_options = ["Dashboard", "Manage Users", "Manage Requests", "My Profile"]
    else:
        nav_options = ["View Donors", "View Blood Requests", "Dashboard", "My Profile"]
    nav_icons = {
        "Dashboard": "📊", "Manage Users": "👥", "Manage Requests": "🗂️", "My Profile": "👤",
        "View Donors": "🩸", "View Blood Requests": "🚨",
    }
    tab_map = dict(zip(nav_options, st.tabs([f"{nav_icons[n]}  {n}" for n in nav_options])))

    if "flash" in st.session_state:
        st.success(st.session_state.pop("flash"))

    # ---------------- DASHBOARD ----------------
    with tab_map["Dashboard"]:
        import pandas as pd
        section_title("Dashboard", "A quick overview of donors and requests")
        stats = get_stats()
        c1, c2, c3 = st.columns(3)
        c1.metric("Registered donors", stats["donors"])
        c2.metric("Active requests", stats["active"])
        c3.metric("Emergency requests", stats["emergency"])
        c4, c5, _c6 = st.columns(3)
        c4.metric("Donor responses", stats["responses"])
        if is_admin:
            c5.metric("Registered users", stats["users"])
        st.write("")
        ch1, ch2 = st.columns(2)
        with ch1:
            with st.container(border=True):
                card_marker()
                st.markdown("**Donors by blood group**")
                st.bar_chart(pd.DataFrame({"Donors": [stats["donors_by_group"].get(g, 0) for g in BLOOD_GROUPS]}, index=BLOOD_GROUPS))
        with ch2:
            with st.container(border=True):
                card_marker()
                st.markdown("**Active requests by blood group**")
                st.bar_chart(pd.DataFrame({"Requests": [stats["requests_by_group"].get(g, 0) for g in BLOOD_GROUPS]}, index=BLOOD_GROUPS))

    # ---------------- VIEW DONORS ----------------
    if "View Donors" in tab_map:
      with tab_map["View Donors"]:
        section_title("List of Donors", "Search registered donors and see who is eligible right now")

        # One-click "become a donor" for Donor / Both roles
        if current_user["role"] in ("Donor", "Both"):
            with st.container(border=True):
                card_marker()
                st.markdown("**Your donor status**")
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

        # Search and filter
        with st.container(border=True):
            card_marker()
            st.markdown("**Search & filter**")
            f1, f2 = st.columns(2)
            with f1:
                f_group = st.selectbox("Blood group needed", ["All"] + BLOOD_GROUPS, key="df_group")
            with f2:
                f_city = st.text_input("City contains", key="df_city")
            fc1, fc2 = st.columns(2)
            with fc1:
                f_compat = st.checkbox("Include compatible donors (e.g. O- and O+ for an A+ patient)", key="df_compat")
            with fc2:
                f_eligible = st.checkbox("Show only eligible donors", value=True, key="df_eligible")

        donors = get_donor_rows()
        if f_group != "All":
            allowed = COMPATIBLE_DONORS[f_group] if f_compat else [f_group]
            donors = [d for d in donors if d["blood_group"] in allowed]
        if f_city.strip():
            donors = [d for d in donors if f_city.strip().lower() in d["city"].lower()]
        if f_eligible:
            donors = [d for d in donors if d["eligible"]]

        st.caption(f"{len(donors)} donor(s) found")
        page_items, page, total_pages = paginate(donors, "donors", (f_group, f_compat, f_city.strip().lower(), f_eligible))
        if page_items:
            donor_table_rows = []
            for d in page_items:
                if d["eligible"]:
                    status = "Eligible"
                elif d["next_date"] and not d["medical"]:
                    status = f"Not eligible right now (next eligible on {d['next_date'].isoformat()})"
                else:
                    status = "Not eligible right now"
                donor_table_rows.append([
                    d["name"], blood_pill(d["blood_group"]), d["city"], d["age"],
                    d["phone"], d["email"], badge(status, "ok" if d["eligible"] else "bad"),
                ])
            html_table(["Name", "Blood Group", "City", "Age", "Phone", "Email", "Status"], donor_table_rows)
            pager("donors", page, total_pages)
        else:
            st.info("No donors found.")

    # ---------------- VIEW BLOOD REQUESTS ----------------
    if "View Blood Requests" in tab_map:
      with tab_map["View Blood Requests"]:
        section_title("List of Blood Requests", "Emergencies are shown first, then by the nearest required-by date")

        # "Add Request" for Acceptor / Both roles (hospitals are always Acceptors)
        if current_user["role"] in ("Acceptor", "Both"):
            if st.button("Add Request"):
                st.session_state.show_request_form = True

            if st.session_state.get("show_request_form"):
                with st.container(border=True):
                    card_marker()
                    st.markdown("**Request Blood**")
                    rq1, rq2 = st.columns(2)
                    with rq1:
                        blood_group_request=st.selectbox("Required Blood Group",BLOOD_GROUPS)
                        phone_request=st.text_input("Contact Number")
                        is_emergency=st.checkbox("This is an emergency")
                    with rq2:
                        age_request=st.number_input("Age of the Person",min_value=1,max_value=120)
                        required_by=st.date_input("Blood Required By",value=date.today(),min_value=date.today())
                    location=st.text_area("Location")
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

        # Filters
        with st.container(border=True):
            card_marker()
            st.markdown("**Search & filter**")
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

        st.caption(f"{len(requests)} active request(s) found")
        if page_items:
            for req in page_items:
                rid, owner_id, bg, age, loc, phone, emergency, req_by = req
                age_text = age if age is not None else "N/A"
                with st.container(border=True):
                    card_marker()
                    request_header(bg, emergency)
                    detail_grid([("Age", age_text), ("Location", loc), ("Contact", phone), ("Required By", req_by or 'N/A')])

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
                            st.markdown(f"**Willing donors ({len(responses)})**")
                            if responses:
                                html_table(
                                    ["Name", "Phone", "Email", "City", "Blood Group", "Offered on"],
                                    [[r[0], r[2], r[1], r[3], blood_pill(r[4]), r[5]] for r in responses])
                            else:
                                st.write("Nobody has offered yet. You can also contact the donors below or check View Donors.")

                            willing_emails = {r[1] for r in responses}
                            compatible = [d for d in donor_rows
                                          if d["eligible"] and d["id"] != uid and d["email"] not in willing_emails
                                          and d["blood_group"] in COMPATIBLE_DONORS.get(bg, [])]
                            # donors whose city appears in the request location come first
                            compatible.sort(key=lambda d: not (d["city"] and d["city"].lower() in (loc or "").lower()))
                            st.markdown(f"**Compatible donors you can contact ({len(compatible)})**")
                            if compatible:
                                comp_rows = []
                                for d in compatible[:5]:
                                    same_city = d["city"] and d["city"].lower() in (loc or "").lower()
                                    comp_rows.append([d["name"], d["phone"], blood_pill(d["blood_group"]), d["city"],
                                                      badge("Same city", "ok") if same_city else ""])
                                html_table(["Name", "Phone", "Blood Group", "City", "Match"], comp_rows)
                            if len(compatible) > 5:
                                st.write("Showing the first 5. Use the filters in View Donors to see more.")

                            default_date = max(date.fromisoformat(req_by), date.today()) if req_by else date.today()
                            new_date = st.date_input("Change required-by date", value=default_date, min_value=date.today(), key=f"date_{rid}")
                            b1, b2, _b3 = st.columns([1, 1, 3])
                            with b1:
                                if st.button("Update Date", key=f"upd_{rid}"):
                                    update_request_date(rid, uid, new_date)
                                    st.session_state.flash = "Request date updated."
                                    st.rerun()
                            with b2:
                                if st.button("Delete Request", key=f"del_{rid}"):
                                    delete_request(rid, uid)
                                    st.session_state.flash = "Request deleted."
                                    st.rerun()
            pager("requests", page, total_pages)
        else:
            st.info("No blood requests found.")

        # Requests that passed their date and were auto-cancelled
        cancelled = get_cancelled_requests(uid)
        if cancelled:
            with st.expander(f"My expired / cancelled requests ({len(cancelled)})"):
                for c in cancelled:
                    with st.container(border=True):
                        card_marker()
                        detail_grid([("Blood Group", blood_pill(c[1])), ("Location", c[2]), ("Was required by", c[3])])
                        new_date = st.date_input("Set a new date to re-activate", value=date.today(), min_value=date.today(), key=f"rdate_{c[0]}")
                        cb1, cb2, _cb3 = st.columns([1, 1, 3])
                        with cb1:
                            if st.button("Re-activate Request", key=f"react_{c[0]}"):
                                update_request_date(c[0], uid, new_date)
                                st.session_state.flash = "Request re-activated."
                                st.rerun()
                        with cb2:
                            if st.button("Delete Request", key=f"cdel_{c[0]}"):
                                delete_request(c[0], uid)
                                st.session_state.flash = "Request deleted."
                                st.rerun()

    # ---------------- ADMIN: MANAGE USERS ----------------
    if "Manage Users" in tab_map:
      with tab_map["Manage Users"]:
        section_title("All Users", "Every registered account on the portal")
        users = get_all_users()
        page_items, page, total_pages = paginate(users, "adm_users", len(users))
        if page_items:
            user_widths = [2, 3, 2, 1.5, 1.8, 1.2, 1.6]
            table_head(user_widths, ["Name", "Email", "Phone", "City", "Type", "Role", ""])
            for u in page_items:
                row = table_row(user_widths, [u[1], u[2], u[3], u[4], u[5], u[6]])
                if st.session_state.get("pending_user_delete") == u[0]:
                    st.warning(f"Delete {u[1]} and all their donor entries, requests and responses?")
                    y1, y2, _y3 = st.columns([1.5, 1, 4])
                    with y1:
                        if st.button("Yes, delete this user", key=f"yes_{u[0]}"):
                            delete_account(u[0])
                            st.session_state.pending_user_delete = None
                            st.session_state.flash = "User deleted."
                            st.rerun()
                    with y2:
                        if st.button("Cancel", key=f"no_{u[0]}"):
                            st.session_state.pending_user_delete = None
                            st.rerun()
                elif row[-1].button("Delete User", key=f"adu_{u[0]}"):
                    st.session_state.pending_user_delete = u[0]
                    st.rerun()
            pager("adm_users", page, total_pages)
        else:
            st.info("No users yet.")

    # ---------------- ADMIN: MANAGE REQUESTS ----------------
    if "Manage Requests" in tab_map:
      with tab_map["Manage Requests"]:
        section_title("All Requests", "Active, cancelled and emergency requests from every user")
        all_reqs = get_all_requests()
        page_items, page, total_pages = paginate(all_reqs, "adm_reqs", len(all_reqs))
        if page_items:
            req_widths = [2, 1.8, 3, 2, 1.6, 1.3, 1.7]
            table_head(req_widths, ["Posted by", "Blood Group", "Location", "Contact", "Required By", "Status", ""])
            for r in page_items:
                group_cell = combine(blood_pill(r[2]), badge("EMERGENCY", "bad")) if r[5] else blood_pill(r[2])
                row = table_row(req_widths, [r[1], group_cell, r[3], r[4], r[6] or 'N/A', r[7]])
                if row[-1].button("Delete Request", key=f"adr_{r[0]}"):
                    admin_delete_request(r[0])
                    st.session_state.flash = "Request deleted."
                    st.rerun()
            pager("adm_reqs", page, total_pages)
        else:
            st.info("No requests found.")

    # ---------------- MY PROFILE ----------------
    with tab_map["My Profile"]:
        section_title("My Profile", "Update your details, medical history and password")

        if not is_admin:
            with st.container(border=True):
                card_marker()
                st.markdown("**Edit your details**")
                pc1, pc2 = st.columns(2)
                with pc1:
                    p_name = st.text_input("Full Name", value=current_user["name"] or "", key="prof_name")
                    p_phone = st.text_input("Phone Number", value=current_user["phone"] or "", key="prof_phone")
                with pc2:
                    st.text_input("Email (cannot be changed)", value=current_user["email"], disabled=True, key="prof_email")
                    p_city = st.text_input("City", value=current_user["city"] or "", key="prof_city")
                p_group, p_age = None, None
                if current_user["role"] in ("Donor", "Both"):
                    pd1, pd2 = st.columns(2)
                    with pd1:
                        bg_index = BLOOD_GROUPS.index(current_user["blood_group"]) if current_user["blood_group"] in BLOOD_GROUPS else 0
                        p_group = st.selectbox("Blood Group", BLOOD_GROUPS, index=bg_index, key="prof_group")
                    with pd2:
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
