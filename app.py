"""Smart Healthcare Management App - Streamlit UI."""
import hmac
import json
import sqlite3
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

import database as db
import groq_ai

st.set_page_config(page_title="Smart Healthcare", page_icon="🏥", layout="wide")

BLOOD_GROUPS = ["Unknown", "A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]
GENDERS = ["Female", "Male", "Other"]
STATUSES = ["Scheduled", "Completed", "Cancelled"]


# ---------- Helpers ----------
def secret(name, default=""):
    try:
        return st.secrets.get(name, default)
    except FileNotFoundError:
        return default


def today():
    return datetime.now(ZoneInfo(secret("APP_TIMEZONE", "Asia/Karachi"))).date()


def age_of(dob):
    born, now = date.fromisoformat(dob), today()
    return now.year - born.year - ((now.month, now.day) < (born.month, born.day))


def form_key(name):
    """Kamyab save ke baad key badalti hai, is se form khali ho jata hai."""
    return f"{name}_{st.session_state.get('v_' + name, 0)}"


def saved(message, form=None):
    if form:
        st.session_state["v_" + form] = st.session_state.get("v_" + form, 0) + 1
    st.session_state["flash"] = message
    st.rerun()


def show_table(rows, empty="Abhi koi data nahi hai."):
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    else:
        st.info(empty)


def pick(label, rows, text, key):
    """Rows mein se ek chunne ka dropdown; chuni hui row wapas deta hai."""
    by_id = {r["id"]: r for r in rows}
    chosen = st.selectbox(label, list(by_id), format_func=lambda i: text(by_id[i]), key=key)
    return by_id[chosen]


def patient_label(p):
    return f"#{p['id']} - {p['name']} ({p['phone']})"


def all_patients():
    return db.query("SELECT * FROM patients ORDER BY name")


# ---------- Login ----------
def login():
    if st.session_state.get("logged_in"):
        return
    st.title("🏥 Smart Healthcare - Login")
    password = str(secret("APP_PASSWORD"))
    if not password:
        st.error("APP_PASSWORD set nahi hai. Streamlit Secrets mein add karein (README dekhein).")
        st.stop()
    with st.form("login"):
        entered = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Login")
    if submitted:
        if hmac.compare_digest(entered.encode(), password.encode()):
            st.session_state["logged_in"] = True
            st.rerun()
        st.error("Ghalat password.")
    st.stop()


# ---------- Pages ----------
def dashboard():
    st.header("📊 Dashboard")
    day = today().isoformat()
    count = lambda sql, p=(): db.query(sql, p)[0]["n"]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Patients", count("SELECT COUNT(*) n FROM patients"))
    c2.metric("Active doctors", count("SELECT COUNT(*) n FROM doctors WHERE active=1"))
    c3.metric("Aaj ki appointments", count(
        "SELECT COUNT(*) n FROM appointments WHERE date=? AND status!='Cancelled'", (day,)))
    unpaid = db.query("SELECT COALESCE(SUM(amount),0) n FROM bills WHERE status='Unpaid'")[0]["n"]
    c4.metric("Unpaid bills (Rs)", f"{unpaid:,.0f}")

    st.subheader("Aane wali appointments")
    show_table(db.query(
        """SELECT a.date, a.time, p.name AS patient, d.name AS doctor, a.reason
           FROM appointments a JOIN patients p ON p.id=a.patient_id
           JOIN doctors d ON d.id=a.doctor_id
           WHERE a.date>=? AND a.status='Scheduled' ORDER BY a.date, a.time LIMIT 20""",
        (day,)))


def patient_fields(p):
    """Add aur Edit dono forms ke liye fields. p = purana data ya {}."""
    name = st.text_input("Full name *", p.get("name", ""))
    c1, c2, c3 = st.columns(3)
    dob = c1.date_input("Date of birth *",
                        date.fromisoformat(p["dob"]) if p else date(2000, 1, 1),
                        min_value=date(1900, 1, 1), max_value=today())
    gender = c2.selectbox("Gender", GENDERS, index=GENDERS.index(p["gender"]) if p else 0)
    blood = c3.selectbox("Blood group", BLOOD_GROUPS,
                         index=BLOOD_GROUPS.index(p["blood_group"]) if p else 0)
    phone = st.text_input("Phone *", p.get("phone", ""))
    address = st.text_input("Address", p.get("address", ""))
    allergies = st.text_input("Allergies", p.get("allergies", ""))
    return (name.strip(), dob.isoformat(), gender, phone.strip(), blood,
            address.strip(), allergies.strip())


def patients():
    st.header("🧑‍🤝‍🧑 Patients")
    tab_list, tab_add, tab_edit = st.tabs(["List / Search", "Add patient", "Edit / Delete"])
    rows = all_patients()

    with tab_list:
        term = st.text_input("Naam ya phone se search").strip().lower()
        show_table([{**r, "age": age_of(r["dob"])} for r in rows
                    if term in r["name"].lower() or term in r["phone"].lower()])

    with tab_add:
        with st.form(form_key("patient")):
            values = patient_fields({})
            if st.form_submit_button("Save patient"):
                if not values[0] or not values[3]:
                    st.error("Name aur phone zaroori hain.")
                else:
                    db.execute("""INSERT INTO patients
                        (name,dob,gender,phone,blood_group,address,allergies)
                        VALUES (?,?,?,?,?,?,?)""", values)
                    saved("Patient save ho gaya.", "patient")

    with tab_edit:
        if not rows:
            st.info("Pehle patient add karein.")
            return
        p = pick("Patient", rows, patient_label, "edit_patient")
        with st.form(f"edit_{p['id']}"):
            values = patient_fields(p)
            if st.form_submit_button("Update"):
                if not values[0] or not values[3]:
                    st.error("Name aur phone zaroori hain.")
                else:
                    db.execute("""UPDATE patients SET name=?,dob=?,gender=?,phone=?,
                        blood_group=?,address=?,allergies=? WHERE id=?""", (*values, p["id"]))
                    saved("Patient update ho gaya.")
        sure = st.checkbox("Haan, is patient ka saara data delete karein",
                           key=f"sure_{p['id']}")
        if st.button("Delete patient", disabled=not sure):
            db.execute("DELETE FROM patients WHERE id=?", (p["id"],))
            saved("Patient delete ho gaya.")


def doctors():
    st.header("👨‍⚕️ Doctors")
    with st.form(form_key("doctor")):
        name = st.text_input("Doctor name *").strip()
        spec = st.text_input("Specialization *").strip()
        phone = st.text_input("Phone").strip()
        if st.form_submit_button("Add doctor"):
            if not name or not spec:
                st.error("Name aur specialization zaroori hain.")
            else:
                db.execute("INSERT INTO doctors (name,specialization,phone) VALUES (?,?,?)",
                           (name, spec, phone))
                saved("Doctor add ho gaya.", "doctor")

    rows = db.query("SELECT * FROM doctors ORDER BY name")
    show_table([{**r, "active": "Yes" if r["active"] else "No"} for r in rows])
    if rows:
        d = pick("Status badlein", rows,
                 lambda r: f"{r['name']} - {'Active' if r['active'] else 'Inactive'}", "doc_pick")
        if st.button("Deactivate" if d["active"] else "Activate"):
            db.execute("UPDATE doctors SET active=? WHERE id=?", (0 if d["active"] else 1, d["id"]))
            saved("Doctor ka status update ho gaya.")


def appointments():
    st.header("📅 Appointments")
    people = all_patients()
    docs = db.query("SELECT * FROM doctors WHERE active=1 ORDER BY name")
    if not people or not docs:
        st.warning("Appointment ke liye kam az kam 1 patient aur 1 active doctor chahiye.")
    else:
        with st.form(form_key("appt")):
            p = pick("Patient", people, patient_label, "appt_patient")
            d = pick("Doctor", docs, lambda r: f"{r['name']} ({r['specialization']})", "appt_doc")
            c1, c2 = st.columns(2)
            day = c1.date_input("Date", today(), min_value=today())
            slot = c2.time_input("Time", time(10, 0), step=900)
            reason = st.text_input("Reason").strip()
            if st.form_submit_button("Book appointment"):
                try:
                    db.execute("""INSERT INTO appointments (patient_id,doctor_id,date,time,reason)
                        VALUES (?,?,?,?,?)""",
                        (p["id"], d["id"], day.isoformat(), slot.strftime("%H:%M"), reason))
                except sqlite3.IntegrityError:
                    st.error("Is doctor ka yeh time pehle se booked hai.")
                else:
                    saved("Appointment book ho gayi.", "appt")

    rows = db.query(
        """SELECT a.id, a.date, a.time, p.name AS patient, d.name AS doctor, a.reason, a.status
           FROM appointments a JOIN patients p ON p.id=a.patient_id
           JOIN doctors d ON d.id=a.doctor_id ORDER BY a.date DESC, a.time DESC""")
    st.subheader("Saari appointments")
    show_table(rows)
    if rows:
        a = pick("Appointment update", rows,
                 lambda r: f"#{r['id']} {r['date']} {r['time']} - {r['patient']}", "appt_update")
        status = st.selectbox("Status", STATUSES, index=STATUSES.index(a["status"]),
                              key=f"status_{a['id']}")
        if st.button("Update status"):
            try:
                db.execute("UPDATE appointments SET status=? WHERE id=?", (status, a["id"]))
            except sqlite3.IntegrityError:
                st.error("Yeh slot ab kisi aur ko mil chuka hai.")
            else:
                saved("Status update ho gaya.")


def records():
    st.header("📋 Medical Records & Vitals")
    people = all_patients()
    if not people:
        st.info("Pehle patient add karein.")
        return
    p = pick("Patient", people, patient_label, "record_patient")
    if p["allergies"]:
        st.warning(f"Allergies: {p['allergies']}")

    with st.form(f"{form_key('record')}_{p['id']}"):
        st.caption("Jo reading nahi li, usay khali chhor dein.")
        c1, c2, c3 = st.columns(3)
        sys_bp = c1.number_input("BP Systolic", 50, 300, None)
        dia_bp = c2.number_input("BP Diastolic", 30, 200, None)
        heart = c3.number_input("Heart rate (bpm)", 20, 250, None)
        temp = c1.number_input("Temperature (°F)", 85.0, 115.0, None, format="%.1f")
        sugar = c2.number_input("Blood sugar (mg/dL)", 20, 1000, None)
        weight = c3.number_input("Weight (kg)", 0.5, 400.0, None, format="%.1f")
        diagnosis = st.text_area("Diagnosis / Notes").strip()
        prescription = st.text_area("Prescription").strip()
        if st.form_submit_button("Save record"):
            readings = (sys_bp, dia_bp, heart, temp, sugar, weight)
            if all(v is None for v in readings) and not diagnosis and not prescription:
                st.error("Kam az kam ek field bharein.")
            elif sys_bp and dia_bp and dia_bp >= sys_bp:
                st.error("Diastolic BP, systolic se kam hona chahiye.")
            else:
                db.execute("""INSERT INTO records (patient_id,date,systolic,diastolic,
                    heart_rate,temperature,sugar,weight,diagnosis,prescription)
                    VALUES (?,?,?,?,?,?,?,?,?,?)""",
                    (p["id"], today().isoformat(), *readings, diagnosis, prescription))
                saved("Record save ho gaya.", "record")

    history = db.query("SELECT * FROM records WHERE patient_id=? ORDER BY date, id", (p["id"],))
    st.subheader("History")
    show_table([{k: v for k, v in r.items() if k not in ("id", "patient_id")} for r in history])
    if len(history) > 1:
        chart = pd.DataFrame(history)[["systolic", "diastolic", "heart_rate", "sugar"]]
        chart = chart.apply(pd.to_numeric).dropna(axis=1, how="all")
        if not chart.empty:
            chart.index = range(1, len(chart) + 1)
            st.caption("Vitals trend (visit number ke hisaab se)")
            st.line_chart(chart)


def billing():
    st.header("💳 Billing")
    people = all_patients()
    if people:
        with st.form(form_key("bill")):
            p = pick("Patient", people, patient_label, "bill_patient")
            text = st.text_input("Description *").strip()
            amount = st.number_input("Amount (Rs)", 0.0, step=100.0)
            if st.form_submit_button("Create bill"):
                if not text or amount <= 0:
                    st.error("Description aur 0 se zyada amount zaroori hai.")
                else:
                    db.execute("""INSERT INTO bills (patient_id,date,description,amount)
                        VALUES (?,?,?,?)""", (p["id"], today().isoformat(), text, amount))
                    saved("Bill ban gaya.", "bill")
    else:
        st.info("Pehle patient add karein.")

    rows = db.query("""SELECT b.id, b.date, p.name AS patient, b.description, b.amount, b.status
                       FROM bills b JOIN patients p ON p.id=b.patient_id ORDER BY b.id DESC""")
    show_table(rows)
    unpaid = [r for r in rows if r["status"] == "Unpaid"]
    if unpaid:
        bill = pick("Unpaid bill", unpaid,
                    lambda r: f"#{r['id']} {r['patient']} - Rs {r['amount']:,.0f}", "pay_pick")
        if st.button("Mark as Paid"):
            db.execute("UPDATE bills SET status='Paid' WHERE id=?", (bill["id"],))
            saved("Bill paid mark ho gaya.")


def call_ai(messages, language):
    with st.spinner("AI soch raha hai..."):
        return groq_ai.ask_groq(secret("GROQ_API_KEY"), messages, language,
                                secret("GROQ_MODEL", groq_ai.DEFAULT_MODEL))


def ai_assistant():
    st.header("🤖 AI Health Assistant (Groq)")
    st.warning("AI ka jawab doctor ka mashwara nahi hai. Emergency mein foran hospital jayen "
               "(Pakistan: 1122). Naam, phone ya CNIC na likhein - text Groq ko jata hai.")
    language = st.selectbox("Jawab ki zaban", ["English", "Roman Urdu", "Urdu"])
    tab_chat, tab_summary = st.tabs(["Chat", "Patient summary"])

    with tab_chat:
        history = st.session_state.setdefault("chat", [])
        with st.form("chat_form", clear_on_submit=True):
            question = st.text_area("Sawal ya symptoms likhein").strip()
            send = st.form_submit_button("Send")
        if send and question:
            messages = history[-8:] + [{"role": "user", "content": question}]
            try:
                answer = call_ai(messages, language)
            except groq_ai.AIError as error:
                st.error(str(error))
                st.code(question, language=None)  # sawal zaya na ho
            else:
                history.extend([messages[-1], {"role": "assistant", "content": answer}])
        for message in history:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])
        if history and st.button("Clear chat"):
            history.clear()
            st.rerun()

    with tab_summary:
        people = all_patients()
        if not people:
            st.info("Pehle patient add karein.")
            return
        p = pick("Patient", people, patient_label, "ai_patient")
        st.caption("Umar, gender, blood group, allergies aur records Groq ko bheje jayenge. "
                   "Patient ki ijazat ke baghair asli data na bhejein.")
        if st.button("Generate summary"):
            history = db.query(
                "SELECT * FROM records WHERE patient_id=? ORDER BY date DESC, id DESC LIMIT 5",
                (p["id"],))
            if not history:
                st.info("Is patient ka koi record nahi.")
                return
            prompt = groq_ai.patient_summary_prompt(
                age_of(p["dob"]), p["gender"], p["blood_group"], p["allergies"], history)
            try:
                st.markdown(call_ai([{"role": "user", "content": prompt}], language))
            except groq_ai.AIError as error:
                st.error(str(error))


def backup():
    st.header("💾 Backup / Restore")
    st.info("Streamlit Cloud restart par local database mit sakta hai. Backup zaroor lete rahein.")
    st.download_button("Backup download karein", json.dumps(db.export_all(), indent=2),
                       f"healthcare_backup_{today()}.json", "application/json")
    file = st.file_uploader("Backup file se restore", type="json")
    sure = st.checkbox("Haan, maujooda data replace kar dein")
    if st.button("Restore", disabled=not (file and sure)):
        try:
            db.import_all(json.loads(file.getvalue()))
        except (ValueError, sqlite3.Error) as error:
            st.error(f"Restore nahi hua: {error}")
        else:
            saved("Data restore ho gaya.")


# ---------- Main ----------
PAGES = {
    "Dashboard": dashboard,
    "Patients": patients,
    "Doctors": doctors,
    "Appointments": appointments,
    "Medical Records": records,
    "Billing": billing,
    "AI Assistant": ai_assistant,
    "Backup": backup,
}


def main():
    login()
    db.init_db()
    st.sidebar.title("🏥 Smart Healthcare")
    choice = st.sidebar.radio("Menu", list(PAGES))
    if st.sidebar.button("Logout"):
        st.session_state.clear()
        st.rerun()
    if "flash" in st.session_state:
        st.success(st.session_state.pop("flash"))
    PAGES[choice]()


main()
