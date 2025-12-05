# app.py
"""
Streamlit app for client submission + support dashboard.
Instructions:
  1) Update DB_CONFIG with your MySQL credentials.
  2) Run: streamlit run app.py
"""

import streamlit as st
import mysql.connector
import hashlib
import os
import re
from datetime import datetime
import pandas as pd
from io import BytesIO

# ---------- CONFIG ----------
DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "your_mysql_password",
    "database": "support_system"
}

# Background images (as provided)
LOGIN_BG = "https://pin.it/1czefWcdD"
CLIENT_BG = "https://pin.it/ou3bHeEld"
SUPPORT_BG = "https://pin.it/3A7Zhhg4O"
# ----------------------------

st.set_page_config(page_title="Support System", layout="wide")

# ---------- UTIL ----------
def get_db_conn():
    return mysql.connector.connect(**DB_CONFIG)

def hash_password(password: str, salt_hex: str = None):
    if salt_hex:
        salt = bytes.fromhex(salt_hex)
    else:
        salt = os.urandom(16)
    h = hashlib.sha256(salt + password.encode('utf-8')).hexdigest()
    return h, salt.hex()

EMAIL_RE = re.compile(r"^[\w\.-]+@[\w\.-]+\.\w+$")
PHONE_RE = re.compile(r"^\d{10}$")

def validate_email(email):
    return EMAIL_RE.match(email)

def validate_phone_digits(phone):
    return PHONE_RE.match(phone)

# Simple CSS background injection
def set_background(url):
    css = f"""
    <style>
    body {{
        background-image: url("{url}");
        background-size: cover;
        background-attachment: fixed;
    }}
    .stApp {{
        background: rgba(255,255,255,0.88);
        padding: 1rem;
        border-radius: 10px;
    }}
    </style>
    """
    st.markdown(css, unsafe_allow_html=True)

# Session helpers
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
if "user" not in st.session_state:
    st.session_state.user = None

# ---------- AUTH ----------
def register_client(name, email, phone, password):
    if not validate_email(email):
        return False, "Invalid email format."
    if not validate_phone_digits(phone):
        return False, "Phone must be 10 digits (digits only)."
    # hash
    h, salt = hash_password(password)
    conn = get_db_conn()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            INSERT INTO users (name, email, phone, role, password_hash, salt, created_at)
            VALUES (%s,%s,%s,%s,%s,%s,%s)
        """, (name, email, "+{}" .format(phone), 'client', h, salt, datetime.utcnow()))
        conn.commit()
        return True, "Account created."
    except mysql.connector.IntegrityError:
        return False, "Email already registered."
    finally:
        cursor.close()
        conn.close()

def login(email, password, role):
    conn = get_db_conn()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM users WHERE email=%s AND role=%s", (email, role))
        user = cursor.fetchone()
        if not user:
            return False, "No such user (or role mismatch)."
        # verify
        stored_hash = user['password_hash']
        salt = user['salt']
        h, _ = hash_password(password, salt_hex=salt)
        if h == stored_hash:
            # set session
            st.session_state.logged_in = True
            st.session_state.user = {
                "id": user['id'],
                "name": user['name'],
                "email": user['email'],
                "phone": user['phone'],
                "role": user['role']
            }
            return True, "Login successful."
        else:
            return False, "Email or password is wrong."
    finally:
        cursor.close()
        conn.close()

# ---------- QUERY OPERATIONS ----------
def create_query(user_id, mail_id, mobile_number, query_heading, query_description):
    conn = get_db_conn()
    cursor = conn.cursor()
    now = datetime.utcnow()
    cursor.execute("""
        INSERT INTO queries
        (user_id, mail_id, mobile_number, query_heading, query_description, status, query_created_time)
        VALUES (%s,%s,%s,%s,%s,'Open',%s)
    """, (user_id, mail_id, mobile_number, query_heading, query_description, now))
    conn.commit()
    cursor.close()
    conn.close()

def fetch_user_queries(user_id):
    conn = get_db_conn()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM queries WHERE user_id=%s ORDER BY query_created_time DESC", (user_id,))
    rows = cursor.fetchall()
    cursor.close()
    conn.close()
    return rows

def fetch_all_queries(status_filter=None):
    conn = get_db_conn()
    cursor = conn.cursor(dictionary=True)
    if status_filter and status_filter != "All":
        cursor.execute("SELECT q.*, u.name as client_name FROM queries q JOIN users u ON q.user_id = u.id WHERE q.status=%s ORDER BY q.query_created_time DESC", (status_filter,))
    else:
        cursor.execute("SELECT q.*, u.name as client_name FROM queries q JOIN users u ON q.user_id = u.id ORDER BY q.query_created_time DESC")
    rows = cursor.fetchall()
    cursor.close()
    conn.close()
    return rows

def close_query(query_id):
    now = datetime.utcnow()
    conn = get_db_conn()
    cursor = conn.cursor()
    cursor.execute("UPDATE queries SET status='Closed', query_closed_time=%s WHERE query_id=%s", (now, query_id))
    conn.commit()
    cursor.close()
    conn.close()

# ---------- UI ----------
def logout():
    st.session_state.logged_in = False
    st.session_state.user = None

def login_register_page():
    set_background(LOGIN_BG)

    st.title("Welcome — Login / Register")
    col1, col2 = st.columns([2,1])
    with col1:
        mode = st.radio("Select", ["Login", "Register"], index=0)
        role = st.selectbox("Role", ["client", "support"], help="Choose role: 'client' or 'support'")

        # If role == support -> only Login allowed (support cannot register)
        if role == "support" and mode == "Register":
            st.info("Support team members cannot register here. Use the Login option.")
            mode = "Login"  # force

        if mode == "Login":
            st.subheader("Login")
            login_email = st.text_input("Email")
            login_password = st.text_input("Password", type="password")
            if st.button("Login"):
                ok, msg = login(login_email.strip(), login_password, role)
                if ok:
                    st.success(msg)
                    # show redirect message
                    if role == "client":
                        st.experimental_rerun()
                    else:
                        st.experimental_rerun()
                else:
                    st.error(msg)
                    st.warning("Retry or switch to Register (clients only).")
        else:
            # Register (clients only)
            st.subheader("New Client Registration")
            name = st.text_input("Full Name")
            email = st.text_input("Email")
            phone = st.text_input("Phone (10 digits only)")
            password = st.text_input("Password", type="password")
            password2 = st.text_input("Confirm Password", type="password")
            if st.button("Create Account"):
                if not name or not email or not phone or not password:
                    st.error("All fields are required.")
                elif password != password2:
                    st.error("Passwords do not match.")
                elif not validate_email(email):
                    st.error("Invalid email.")
                elif not validate_phone_digits(phone):
                    st.error("Phone must be exactly 10 digits.")
                else:
                    ok, msg = register_client(name.strip(), email.strip(), phone.strip(), password)
                    if ok:
                        st.success("Account created. You may now login.")
                    else:
                        st.error(msg)

def client_submission_page():
    set_background(CLIENT_BG)
    st.header(f"Client Portal — {st.session_state.user['name']}")
    st.button("Logout", on_click=logout)

    st.markdown("**Notifications / My Queries**")
    # show previous queries (notification)
    queries = fetch_user_queries(st.session_state.user['id'])
    if queries:
        df = pd.DataFrame(queries)
        # show summary
        display_df = df[['query_id','query_heading','query_description','query_created_time','status','query_closed_time']].rename(columns={
            'query_heading':'Title','query_description':'Description','query_created_time':'Created','query_closed_time':'Closed'
        })
        st.dataframe(display_df)
    else:
        st.info("You have no queries yet.")

    st.markdown("---")
    st.subheader("Create a New Query")
    st.markdown("All fields are mandatory (marked with *).")

    with st.form("query_form"):
        title = st.text_input("Query Title *", max_chars=80, placeholder="Type the title here (max 80 chars)...")
        desc = st.text_area("Query Description *", help="Max 800 characters", max_chars=800, placeholder="Type the description here (max 800 chars)...")
        # phone: country code dropdown + 10-digit
        col1, col2 = st.columns([1,2])
        with col1:
            country_code = st.selectbox("Country Code *", ["+1","+44","+33","+91","+61","+49","+81","+86"], index=0)
        with col2:
            phone_digits = st.text_input("Phone number * (10 digits)", max_chars=10, placeholder="e.g., 5551234567")

        submitted = st.form_submit_button("Submit")
        if submitted:
            # validation
            errs = []
            if not title:
                errs.append("Title required.")
            if not desc:
                errs.append("Description required.")
            if not phone_digits or not validate_phone_digits(phone_digits):
                errs.append("Phone must be 10 digits.")
            if errs:
                for e in errs:
                    st.error(e)
            else:
                full_phone = f"{country_code}{phone_digits}"
                # save query
                create_query(st.session_state.user['id'], st.session_state.user['email'], full_phone, title, desc)
                st.success("Query created.")
                st.info("You will see this query in your notifications and support team will receive it.")
                # Refresh
                st.experimental_rerun()

def support_dashboard_page():
    set_background(SUPPORT_BG)
    st.header(f"Support Dashboard — {st.session_state.user['name']}")
    st.button("Logout", on_click=logout)

    st.markdown("Support receives notifications of new queries here. You can filter, view, download, and close queries.")
    # Filter by status
    status_filter = st.selectbox("Filter by status", ["All", "Open", "Closed"])
    queries = fetch_all_queries(status_filter=status_filter)
    if queries:
        df = pd.DataFrame(queries)
        # format columns
        df_display = df.rename(columns={
            'query_id':'Query ID',
            'client_name':'Client Name',
            'mobile_number':'Client Phone',
            'mail_id':'Client Email',
            'query_created_time':'Created',
            'query_heading':'Title',
            'query_description':'Description',
            'query_closed_time':'Closed',
            'status':'Status'
        })[['Query ID','Client Name','Client Phone','Client Email','Created','Title','Description','Closed','Status']]
        st.dataframe(df_display)

        # Download as excel
        to_download = df_display.copy()
        buffer = BytesIO()
        with pd.ExcelWriter(buffer, engine='xlsxwriter') as writer:
            to_download.to_excel(writer, index=False, sheet_name='Queries')
            writer.save()
        buffer.seek(0)
        st.download_button("Download Excel (.xlsx)", data=buffer, file_name="queries.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

        # Option to close queries
        st.markdown("### Close a query")
        q_ids = [row['query_id'] for row in queries if row['status']=='Open']
        if q_ids:
            q_to_close = st.selectbox("Select Open Query ID to close", q_ids)
            if st.button("Close selected query"):
                close_query(q_to_close)
                st.success(f"Query {q_to_close} marked as Closed and closed time recorded.")
                st.experimental_rerun()
        else:
            st.info("No Open queries to close.")
    else:
        st.info("No queries found.")

def main():
    st.title("Support System App")
    if not st.session_state.logged_in:
        login_register_page()
    else:
        # show appropriate page
        role = st.session_state.user['role']
        # show brief success message and then direct to query page (as requested)
        st.success("Login successful.")
        if role == 'client':
            client_submission_page()
        elif role == 'support':
            support_dashboard_page()
        else:
            st.error("Unknown role.")
    
if __name__ == "__main__":
    main()
