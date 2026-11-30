# Blood Donor & Emergency Blood Availability Portal

A web application built with **Python**, **Streamlit**, and **SQLite** that connects eligible blood donors with patients and hospitals in need. It features automated medical eligibility screening, blood-group compatibility matching, emergency prioritization, and an admin management dashboard.

---

##  Key Features

* **Role-Based Access Control:** Supports **Individual** users (`Donor`, `Acceptor`, or `Both`), **Hospitals/Organizations** (`Acceptor`), and a built-in **Administrator** account.
* **Mandatory Medical Screening:** Gates new users until they complete a medical history form, automatically screening out blocking medical conditions, recent procedures (surgeries, transfusions, tattoos/piercings within 6 months), and enforcing a **90-day gap** between donations.
* **Smart Blood Compatibility Matching:** Filters compatible donors (e.g., matching `O-`, `O+`, `A-`, and `A+` donors for an `A+` recipient) and prioritizes donors located in the same city.
* **Emergency Request Tracking:** Flags urgent requests with an **EMERGENCY** badge, sorts active requests by urgency and required-by date, and automatically cancels expired requests.
* **One-Click Donor Response:** Eligible donors can offer help with a single click, securely sharing their contact details with the requester.
* **Interactive Analytics Dashboard:** Displays real-time metrics and bar charts for registered donors and active blood requests by blood group.
* **Built-in Security:** Protects user accounts with salted **PBKDF2-HMAC-SHA256** password hashing (200,000 iterations), strong password validation, and login lockout protection after 5 failed attempts.

---

## 📁 Project Structure

```text
Blood_Donor_Request/
├── assets/
│   └── background.png    # Custom background image for the neon UI theme
├── app.py                # Main Streamlit app: authentication, navigation, and user/admin pages
├── database.py           # SQLite schema, queries, password hashing, and eligibility rules
├── frontend.py           # Custom CSS styling, pagination controls, and medical history form
├── requirements.txt      # Python dependencies (streamlit, pandas)
├── .gitignore            # Excludes local SQLite database and Python cache files
└── README.md             # Project documentation
```

---

##  How to Run Locally

### 1. Clone the repository
```bash
git clone https://github.com
cd Blood_Donor_Request
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Run the application
```bash
streamlit run app.py
```

The app will open automatically in your browser at `http://localhost:8501`.

---

## Default Admin Access

On the first run, the app automatically creates `blood_bank.db` and sets up a default administrator account:
* **Email:** `admin@bloodportal.com`
* **Password:** `Admin@123` *(or set via the `ADMIN_PASSWORD` environment variable)*

> **Disclaimer:** Donor eligibility checks in this application provide basic preliminary screening only. Final eligibility is always determined by a qualified doctor or blood bank.