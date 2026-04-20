import streamlit as st
import pymongo
import pandas as pd
import plotly.express as px
from datetime import datetime
from bson import ObjectId

# --- DB SETUP ---
@st.cache_resource
def init_connection():
    # Local MongoDB connection string
    return pymongo.MongoClient("mongodb://localhost:27017/")

client = init_connection()
db = client["Enterprise_HMS"]

# --- UI STYLING & LOGO ---
st.set_page_config(page_title="MedCloud Pro | Hospital Management", layout="wide", page_icon="🏥")

# Custom CSS for a modern Look
st.markdown("""
    <style>
    .main { background-color: #f0f2f6; }
    .stMetric { background-color: #ffffff; padding: 20px; border-radius: 12px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); border-left: 5px solid #007bff; }
    .stButton>button { width: 100%; border-radius: 8px; height: 3em; background: linear-gradient(45deg, #007bff, #0056b3); color: white; border: none; transition: 0.3s; }
    .stButton>button:hover { transform: translateY(-2px); box-shadow: 0 4px 8px rgba(0,0,0,0.2); }
    .sidebar-text { text-align: center; font-weight: bold; color: #007bff; margin-bottom: 20px; }
    </style>
    """, unsafe_allow_html=True)

# --- SIDEBAR BRANDING ---
with st.sidebar:
    st.markdown('<div class="sidebar-text"><h1>MEDCLOUD PRO</h1></div>', unsafe_allow_html=True)
    st.image("https://cdn-icons-png.flaticon.com/512/822/822143.png", width=150)
    st.write("---")
    menu = ["📊 Dashboard", "👤 Patient Desk", "📅 Appointments", "🛏️ Ward Mgmt", "🔬 Lab Reports", "💊 Pharmacy", "💳 Billing"]
    choice = st.selectbox("Navigation", menu)
    st.write("---")
    st.info("System Status: Online 🟢")

# --- UTILITY FUNCTIONS ---
def get_list(collection_name):
    return list(db[collection_name].find())

# --- 1. DASHBOARD ---
if choice == "📊 Dashboard":
    st.title("🏥 Hospital Command Center")
    
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Registered Patients", db.patients.count_documents({}))
    
    # Handling staff count safely
    staff_count = db.staff.count_documents({}) if "staff" in db.list_collection_names() else 0
    col2.metric("Staff Online", staff_count + 5) 
    
    col3.metric("Pending Labs", db.lab_reports.count_documents({"status": "Pending"}))
    
    bills = get_list("billing")
    total_rev = sum(item.get('total', 0) for item in bills)
    col4.metric("Revenue (INR)", f"₹{total_rev:,}")

    st.write("---")
    c1, c2 = st.columns(2)
    
    with c1:
        st.subheader("Gender Distribution")
        patients = get_list("patients")
        if patients:
            df = pd.DataFrame(patients)
            if 'gender' in df.columns:
                fig = px.pie(df, names='gender', hole=0.4, color_discrete_sequence=px.colors.sequential.RdBu)
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("Gender data not available.")
        else:
            st.info("No data for charts yet.")

    with c2:
        st.subheader("Recent Patient Admissions")
        if patients:
            df = pd.DataFrame(patients)
            display_cols = [c for c in ['name', 'age', 'blood'] if c in df.columns]
            st.dataframe(df[display_cols].tail(5), use_container_width=True)
        else:
            st.info("No records to show.")

# --- 2. PATIENT DESK ---
elif choice == "👤 Patient Desk":
    st.title("Patient Management")
    tab1, tab2 = st.tabs(["🆕 New Registration", "🔍 Patient Search"])
    
    with tab1:
        with st.form("p_form", clear_on_submit=True):
            col_a, col_b = st.columns(2)
            n = col_a.text_input("Full Name")
            a = col_b.number_input("Age", 0, 120)
            g = col_a.selectbox("Gender", ["Male", "Female", "Other"])
            b = col_b.selectbox("Blood Group", ["A+", "A-", "B+", "B-", "O+", "O-", "AB+", "AB-"])
            hist = st.text_area("Medical History")
            if st.form_submit_button("Register Patient"):
                if n:
                    db.patients.insert_one({"name": n, "age": a, "gender": g, "blood": b, "history": hist, "status": "Active"})
                    st.success(f"Successfully registered {n}!")
                    st.rerun()
                else:
                    st.error("Name is required.")

    with tab2:
        search = st.text_input("Search by Name")
        if search:
            res = db.patients.find_one({"name": {"$regex": search, "$options": "i"}})
            if res:
                st.info(f"Record Found for {res['name']}")
                # Removing ObjectId for display
                res.pop('_id', None)
                st.json(res)
            else:
                st.error("No records found.")

# --- 3. APPOINTMENTS ---
elif choice == "📅 Appointments":
    st.title("Doctor Schedules")
    patients = get_list("patients")
    
    if not patients:
        st.warning("Please register a patient first.")
    else:
        with st.expander("➕ Book New Appointment", expanded=True):
            with st.form("appt_form"):
                p_names = [p['name'] for p in patients]
                selected_p = st.selectbox("Select Patient", p_names)
                doc = st.text_input("Specialist Name")
                date = st.date_input("Consultation Date")
                if st.form_submit_button("Confirm Booking"):
                    db.appointments.insert_one({"patient": selected_p, "doctor": doc, "date": str(date), "status": "Scheduled"})
                    st.toast("Appointment Saved!", icon='✅')

    st.write("---")
    appts = get_list("appointments")
    if appts:
        df_appts = pd.DataFrame(appts).drop(columns=['_id'])
        st.dataframe(df_appts, use_container_width=True)

# --- 4. WARD MGMT ---
elif choice == "🛏️ Ward Mgmt":
    st.title("Bed Availability")
    with st.container():
        st.write("### Register New Bed/Room")
        c1, c2, c3 = st.columns(3)
        room = c1.text_input("Room ID")
        rtype = c2.selectbox("Category", ["ICU", "General", "VIP Suite"])
        if c3.button("Add Room"):
            if room:
                db.wards.insert_one({"room": room, "type": rtype, "status": "Available"})
                st.rerun()
    
    st.write("---")
    beds = get_list("wards")
    if beds:
        df_beds = pd.DataFrame(beds)
        st.table(df_beds[['room', 'type', 'status']])

# --- 5. LAB REPORTS ---
elif choice == "🔬 Lab Reports":
    st.title("Diagnostic Center")
    patients = get_list("patients")
    if patients:
        p_sel = st.selectbox("Select Patient", [p['name'] for p in patients])
        test = st.selectbox("Test Type", ["MRI Scan", "Full Blood Count", "X-Ray Chest", "Biopsy"])
        res = st.text_area("Findings")
        if st.button("Generate Lab Report"):
            db.lab_reports.insert_one({"patient": p_sel, "test": test, "result": res, "status": "Finalized"})
            st.success("Report successfully generated and linked.")

# --- 6. PHARMACY ---
elif choice == "💊 Pharmacy":
    st.title("Pharmacy Inventory")
    col_x, col_y = st.columns([2,1])
    with col_y:
        st.write("### Restock")
        m_name = st.text_input("Medicine")
        qty = st.number_input("Qty", 1)
        if st.button("Add Stock"):
            if m_name:
                db.inventory.update_one({"name": m_name}, {"$inc": {"stock": qty}}, upsert=True)
                st.rerun()
    with col_x:
        st.write("### Available Medicines")
        inv = get_list("inventory")
        if inv: 
            df_inv = pd.DataFrame(inv).drop(columns=['_id'])
            st.dataframe(df_inv, use_container_width=True)

# --- 7. BILLING ---
elif choice == "💳 Billing":
    st.title("Billing & Invoicing")
    patients = get_list("patients")
    if patients:
        target = st.selectbox("Generate Bill For", [p['name'] for p in patients])
        fee = st.number_input("Base Fee (INR)", 500)
        extras = st.number_input("Additional Charges", 0)
        
        if st.button("Process Invoice"):
            total = fee + extras
            db.billing.insert_one({"patient": target, "total": total, "timestamp": datetime.now()})
            st.balloons()
            st.success(f"Invoice of ₹{total} issued to {target}")