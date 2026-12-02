import sqlite3
from datetime import datetime, date, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st
import plotly.express as px

APP_DIR = Path(__file__).parent
DB_PATH = APP_DIR / "labtrace.db"

st.set_page_config(page_title="LabTrace AI", page_icon="🧪", layout="wide")

# -------------------- Database --------------------
def connect():
    return sqlite3.connect(DB_PATH, check_same_thread=False)

def init_db():
    with connect() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS experiments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            experiment_code TEXT UNIQUE,
            title TEXT,
            researcher TEXT,
            sample_id TEXT,
            start_time TEXT,
            status TEXT,
            notes TEXT
        );
        CREATE TABLE IF NOT EXISTS materials (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            category TEXT,
            lot_number TEXT,
            quantity REAL,
            unit TEXT,
            expiry_date TEXT
        );
        CREATE TABLE IF NOT EXISTS usage (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            experiment_code TEXT,
            material_name TEXT,
            quantity REAL,
            unit TEXT,
            used_at TEXT,
            lot_number TEXT
        );
        CREATE TABLE IF NOT EXISTS equipment (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            asset_id TEXT,
            calibration_due TEXT,
            last_calibrated TEXT,
            status TEXT
        );
        CREATE TABLE IF NOT EXISTS sop_checks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            experiment_code TEXT,
            step TEXT,
            completed INTEGER,
            checked_by TEXT,
            checked_at TEXT,
            notes TEXT
        );
        CREATE TABLE IF NOT EXISTS machine_readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            experiment_code TEXT,
            machine_name TEXT,
            metric TEXT,
            value REAL,
            unit TEXT,
            recorded_at TEXT,
            threshold_min REAL,
            threshold_max REAL
        );
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            experiment_code TEXT,
            event_type TEXT,
            description TEXT,
            event_time TEXT,
            severity TEXT,
            source TEXT
        );
        """)

def seed_demo():
    with connect() as con:
        n = con.execute("SELECT COUNT(*) FROM experiments").fetchone()[0]
        if n:
            return
        now = datetime.now()
        experiments = [
            ("EXP-2026-001", "Protein extraction – pea sample", "Researcher A", "PEA-014", (now-timedelta(hours=4)).isoformat(timespec="minutes"), "In progress", "Demo record for prototype"),
            ("EXP-2026-002", "Buffer stability check", "Researcher B", "BUF-022", (now-timedelta(days=1)).isoformat(timespec="minutes"), "Completed", "Demo record for prototype"),
        ]
        con.executemany("""INSERT INTO experiments
            (experiment_code,title,researcher,sample_id,start_time,status,notes)
            VALUES (?,?,?,?,?,?,?)""", experiments)
        materials = [
            ("PBS buffer", "Buffer", "PBS-LOT-104", 850, "mL", (date.today()+timedelta(days=180)).isoformat()),
            ("Tris-HCl", "Chemical", "TRIS-LOT-211", 500, "g", (date.today()+timedelta(days=365)).isoformat()),
            ("Chloroform", "Chemical", "CHCL-LOT-018", 250, "mL", (date.today()+timedelta(days=90)).isoformat()),
            ("Sodium chloride", "Chemical", "NACL-LOT-087", 1000, "g", (date.today()+timedelta(days=500)).isoformat()),
        ]
        con.executemany("""INSERT INTO materials(name,category,lot_number,quantity,unit,expiry_date)
            VALUES (?,?,?,?,?,?)""", materials)
        equipment = [
            ("Analytical balance", "BAL-001", (date.today()+timedelta(days=24)).isoformat(), (date.today()-timedelta(days=66)).isoformat(), "Available"),
            ("Micropipette P200", "PIP-014", (date.today()-timedelta(days=3)).isoformat(), (date.today()-timedelta(days=93)).isoformat(), "Needs calibration"),
            ("Refrigerated centrifuge", "CEN-003", (date.today()+timedelta(days=60)).isoformat(), (date.today()-timedelta(days=30)).isoformat(), "Available"),
        ]
        con.executemany("""INSERT INTO equipment(name,asset_id,calibration_due,last_calibrated,status)
            VALUES (?,?,?,?,?)""", equipment)
        steps = [
            ("EXP-2026-001", "Confirm sample ID and label", 1, "Researcher A", now-timedelta(hours=4), "Label verified"),
            ("EXP-2026-001", "Check equipment calibration status", 0, "Researcher A", now-timedelta(hours=3, minutes=55), "P200 calibration date needs review"),
            ("EXP-2026-001", "Prepare and record buffer lot", 1, "Researcher A", now-timedelta(hours=3, minutes=40), "PBS-LOT-104 recorded"),
            ("EXP-2026-001", "Wear required PPE", 1, "Researcher A", now-timedelta(hours=3, minutes=35), "Self-attested in demo"),
            ("EXP-2026-002", "Verify buffer identity and lot", 1, "Researcher B", now-timedelta(days=1), "Verified"),
        ]
        con.executemany("""INSERT INTO sop_checks(experiment_code,step,completed,checked_by,checked_at,notes)
            VALUES (?,?,?,?,?,?)""", [(a,b,c,d,e.isoformat(timespec="minutes"),f) for a,b,c,d,e,f in steps])
        readings = []
        for i in range(16):
            ts = now-timedelta(hours=4)+timedelta(minutes=15*i)
            temp = 4.0 + (0.2 if i%3 else -0.1)
            if i == 11:
                temp = 9.4
            rpm = 1200 + (i%4)*8
            readings.append(("EXP-2026-001","Refrigerated centrifuge","Temperature",temp,"°C",ts.isoformat(timespec="minutes"),2.0,8.0))
            readings.append(("EXP-2026-001","Refrigerated centrifuge","Speed",rpm,"rpm",ts.isoformat(timespec="minutes"),1000,1400))
        con.executemany("""INSERT INTO machine_readings(experiment_code,machine_name,metric,value,unit,recorded_at,threshold_min,threshold_max)
            VALUES (?,?,?,?,?,?,?,?)""", readings)
        events = [
            ("EXP-2026-001","Experiment started","Experiment record created", (now-timedelta(hours=4)).isoformat(timespec="minutes"),"Info","LIMS"),
            ("EXP-2026-001","SOP step incomplete","Check equipment calibration status is not marked complete", (now-timedelta(hours=3,minutes=55)).isoformat(timespec="minutes"),"Warning","SOP checklist"),
            ("EXP-2026-001","Machine reading outside configured range","Centrifuge temperature recorded at 9.4 °C (configured range: 2–8 °C)", (now-timedelta(hours=1,minutes=15)).isoformat(timespec="minutes"),"High","Machine telemetry"),
        ]
        con.executemany("""INSERT INTO events(experiment_code,event_type,description,event_time,severity,source)
            VALUES (?,?,?,?,?,?)""", events)

def query_df(sql, params=()):
    with connect() as con:
        return pd.read_sql_query(sql, con, params=params)

def execute(sql, params=()):
    with connect() as con:
        con.execute(sql, params)
        con.commit()

init_db()
seed_demo()

# -------------------- Helpers --------------------
def add_event(code, event_type, description, severity="Info", source="User entry", event_time=None):
    execute("""INSERT INTO events(experiment_code,event_type,description,event_time,severity,source)
               VALUES (?,?,?,?,?,?)""",
            (code, event_type, description, (event_time or datetime.now().isoformat(timespec="minutes")), severity, source))

experiments = query_df("SELECT * FROM experiments ORDER BY start_time DESC")
codes = experiments["experiment_code"].tolist() if not experiments.empty else []

# -------------------- Sidebar --------------------
st.sidebar.title("🧪 LabTrace AI")
st.sidebar.caption("Laboratory traceability prototype")
page = st.sidebar.radio("Navigate", [
    "Dashboard", "Experiments", "Chemicals & Buffers",
    "Equipment & Calibration", "SOP Checklist",
    "Machine Data", "Investigation Timeline"
])
st.sidebar.divider()
st.sidebar.caption("Prototype mode • Local SQLite database")
st.sidebar.caption("Demo records are synthetic.")

# -------------------- Dashboard --------------------
if page == "Dashboard":
    st.title("🧪 LabTrace AI")
    st.markdown("### One workspace for laboratory operations and connected systems")
    st.write(
        "Choose how your laboratory wants to use LabTrace AI. You can start with "
        "standalone laboratory records, connect existing systems, or use both together."
    )

    if "labtrace_mode" not in st.session_state:
        st.session_state.labtrace_mode = None

    standalone_col, integration_col = st.columns(2, gap="large")

    with standalone_col:
        with st.container(border=True):
            st.markdown("## 🧫 Standalone Mode")
            st.markdown("**Manage your laboratory directly in LabTrace AI.**")
            st.write(
                "A practical starting point for laboratories that want one place "
                "to record and track day-to-day work."
            )
            st.markdown("""- Register experiments and samples
- Track chemicals, buffers and usage
- Manage equipment and calibration
- Record SOP checks and investigation notes
""")
            if st.button("Use Standalone Mode", key="choose_standalone", type="primary", use_container_width=True):
                st.session_state.labtrace_mode = "Standalone Mode"

    with integration_col:
        with st.container(border=True):
            st.markdown("## 🔗 Integration Mode")
            st.markdown("**Connect the systems your laboratory already uses.**")
            st.write(
                "A path for laboratories that want LabTrace AI to bring existing "
                "LIMS, ELN and instrument data together without replacing those systems."
            )
            st.markdown("""- Import instrument readings from CSV files (prototype feature)
- Plan connections to LIMS and ELN platforms
- Add instrument/API connectors in future phases
- Review incoming data in a shared experiment timeline
""")
            if st.button("Explore Integration Mode", key="choose_integration", use_container_width=True):
                st.session_state.labtrace_mode = "Integration Mode"

    if st.session_state.labtrace_mode == "Standalone Mode":
        st.success("Standalone Mode selected. Use the sidebar to open Experiments, Chemicals & Buffers, Equipment & Calibration, or SOP Checklist.")
    elif st.session_state.labtrace_mode == "Integration Mode":
        st.info("Integration Mode selected. CSV machine-data import is available under Machine Data. Direct LIMS, ELN and instrument connections are planned—not connected in this prototype yet.")

    st.divider()
    st.subheader("Laboratory operations overview")
    exp = query_df("SELECT * FROM experiments")
    eq = query_df("SELECT * FROM equipment")
    mat = query_df("SELECT * FROM materials")
    alerts = query_df("SELECT * FROM events WHERE severity IN ('Warning','High','Critical') ORDER BY event_time DESC")
    c1,c2,c3,c4 = st.columns(4)
    c1.metric("Experiments", len(exp))
    c2.metric("Active experiments", int((exp["status"]=="In progress").sum()) if not exp.empty else 0)
    c3.metric("Equipment records", len(eq))
    c4.metric("Open flags", len(alerts))
    st.divider()
    left,right = st.columns([1.25,1])
    with left:
        st.markdown("#### Recent experiments")
        if exp.empty:
            st.info("No experiments yet.")
        else:
            st.dataframe(exp[["experiment_code","title","researcher","start_time","status"]], use_container_width=True, hide_index=True)
    with right:
        st.markdown("#### Attention required")
        if alerts.empty:
            st.success("No flags currently recorded.")
        else:
            for _, a in alerts.head(5).iterrows():
                st.warning(f"**{a['severity']} · {a['event_type']}**\n\n{a['description']}\n\n{a['event_time']}")
    st.markdown("#### Equipment calibration overview")
    if not eq.empty:
        eq2 = eq.copy()
        eq2["calibration_due"] = pd.to_datetime(eq2["calibration_due"], errors="coerce")
        eq2["calibration_state"] = eq2["calibration_due"].apply(
            lambda x: "Overdue" if pd.notna(x) and x.date() < date.today() else ("Due soon" if pd.notna(x) and (x.date()-date.today()).days <= 30 else "In date")
        )
        st.dataframe(eq2[["name","asset_id","calibration_due","calibration_state"]], use_container_width=True, hide_index=True)

# -------------------- Experiments --------------------
elif page == "Experiments":
    st.title("Experiment records")
    with st.expander("＋ Register a new experiment", expanded=True):
        with st.form("new_experiment"):
            a,b = st.columns(2)
            code = a.text_input("Experiment code", placeholder="EXP-2026-003")
            title = b.text_input("Experiment title")
            researcher = a.text_input("Researcher / badge ID")
            sample = b.text_input("Sample ID")
            status = a.selectbox("Status", ["Planned","In progress","Completed","On hold"])
            notes = st.text_area("Notes")
            submitted = st.form_submit_button("Save experiment", type="primary")
            if submitted:
                if not code.strip() or not title.strip():
                    st.error("Experiment code and title are required.")
                else:
                    try:
                        execute("""INSERT INTO experiments(experiment_code,title,researcher,sample_id,start_time,status,notes)
                                   VALUES (?,?,?,?,?,?,?)""",
                                (code.strip(),title.strip(),researcher.strip(),sample.strip(),datetime.now().isoformat(timespec="minutes"),status,notes))
                        add_event(code.strip(),"Experiment registered",f"{title} registered by {researcher}.")
                        st.success("Experiment saved.")
                        st.rerun()
                    except sqlite3.IntegrityError:
                        st.error("That experiment code already exists.")
    exp = query_df("SELECT * FROM experiments ORDER BY start_time DESC")
    st.dataframe(exp, use_container_width=True, hide_index=True)
    if not exp.empty:
        selected = st.selectbox("View experiment details", exp["experiment_code"].tolist())
        details = exp[exp["experiment_code"]==selected].iloc[0]
        st.info(f"**{details['title']}** · {details['researcher']} · Sample: {details['sample_id']} · Status: {details['status']}")

# -------------------- Chemicals & Buffers --------------------
elif page == "Chemicals & Buffers":
    st.title("Chemicals & buffers")
    with st.expander("＋ Add a chemical or buffer"):
        with st.form("add_material"):
            a,b,c = st.columns(3)
            name = a.text_input("Name")
            category = b.selectbox("Category", ["Chemical","Buffer","Reagent","Other"])
            lot = c.text_input("Lot / batch number")
            d,e,f = st.columns(3)
            qty = d.number_input("Quantity", min_value=0.0, value=0.0)
            unit = e.text_input("Unit", value="mL")
            expiry = f.date_input("Expiry date", value=date.today()+timedelta(days=180))
            if st.form_submit_button("Add inventory item"):
                if name.strip():
                    execute("INSERT INTO materials(name,category,lot_number,quantity,unit,expiry_date) VALUES (?,?,?,?,?,?)",
                            (name,category,lot,qty,unit,expiry.isoformat()))
                    st.success("Inventory item added.")
                    st.rerun()
                else:
                    st.error("Enter a material name.")
    mats = query_df("SELECT * FROM materials ORDER BY name")
    st.dataframe(mats, use_container_width=True, hide_index=True)
    st.markdown("#### Record material usage")
    if codes and not mats.empty:
        with st.form("material_usage"):
            a,b,c = st.columns(3)
            exp_code = a.selectbox("Experiment", codes)
            mat_name = b.selectbox("Material", mats["name"].tolist())
            amount = c.number_input("Amount used", min_value=0.0, value=1.0)
            if st.form_submit_button("Record usage"):
                m = mats[mats["name"]==mat_name].iloc[0]
                execute("INSERT INTO usage(experiment_code,material_name,quantity,unit,used_at,lot_number) VALUES (?,?,?,?,?,?)",
                        (exp_code,mat_name,amount,m["unit"],datetime.now().isoformat(timespec="minutes"),m["lot_number"]))
                execute("UPDATE materials SET quantity=MAX(0,quantity-?) WHERE id=?", (amount,int(m["id"])))
                add_event(exp_code,"Material usage recorded",f"{amount} {m['unit']} of {mat_name} used (lot {m['lot_number']}).","Info","Inventory")
                st.success("Usage recorded and inventory adjusted.")
                st.rerun()
    usage_df = query_df("SELECT * FROM usage ORDER BY used_at DESC")
    if not usage_df.empty:
        st.markdown("#### Recent usage log")
        st.dataframe(usage_df, use_container_width=True, hide_index=True)

# -------------------- Equipment --------------------
elif page == "Equipment & Calibration":
    st.title("Equipment & calibration")
    with st.expander("＋ Register equipment"):
        with st.form("add_equipment"):
            a,b = st.columns(2)
            name = a.text_input("Equipment name")
            asset = b.text_input("Asset ID")
            c,d,e = st.columns(3)
            last = c.date_input("Last calibrated", value=date.today())
            due = d.date_input("Calibration due", value=date.today()+timedelta(days=90))
            status = e.selectbox("Status", ["Available","In use","Under maintenance","Out of service"])
            if st.form_submit_button("Save equipment"):
                if name.strip() and asset.strip():
                    execute("INSERT INTO equipment(name,asset_id,calibration_due,last_calibrated,status) VALUES (?,?,?,?,?)",
                            (name,asset,due.isoformat(),last.isoformat(),status))
                    add_event(None,"Equipment registered",f"{name} ({asset}) added to equipment register.")
                    st.success("Equipment saved.")
                    st.rerun()
                else:
                    st.error("Equipment name and asset ID are required.")
    eq = query_df("SELECT * FROM equipment ORDER BY name")
    if not eq.empty:
        eq["calibration_due"] = pd.to_datetime(eq["calibration_due"], errors="coerce")
        eq["days_to_due"] = eq["calibration_due"].apply(lambda x: (x.date()-date.today()).days if pd.notna(x) else None)
        eq["calibration_flag"] = eq["days_to_due"].apply(lambda x: "OVERDUE" if x is not None and x < 0 else ("DUE SOON" if x is not None and x <= 30 else "OK"))
        st.dataframe(eq, use_container_width=True, hide_index=True)
    st.caption("Calibration status is a reminder based on dates entered; it does not certify equipment fitness.")

# -------------------- SOP --------------------
elif page == "SOP Checklist":
    st.title("SOP checklist")
    if not codes:
        st.info("Register an experiment first.")
    else:
        selected = st.selectbox("Experiment", codes)
        st.markdown("#### Add a checklist step")
        with st.form("add_sop"):
            step = st.text_input("SOP step / requirement")
            owner = st.text_input("Checked by / badge ID")
            notes = st.text_input("Notes or evidence reference")
            done = st.checkbox("Mark completed")
            if st.form_submit_button("Add SOP record"):
                if step.strip():
                    execute("INSERT INTO sop_checks(experiment_code,step,completed,checked_by,checked_at,notes) VALUES (?,?,?,?,?,?)",
                            (selected,step,int(done),owner,datetime.now().isoformat(timespec="minutes"),notes))
                    add_event(selected,"SOP checklist updated",f"{step} — {'completed' if done else 'not completed'}",
                              "Info" if done else "Warning","SOP checklist")
                    st.success("SOP record saved.")
                    st.rerun()
                else:
                    st.error("Enter a checklist step.")
        checks = query_df("SELECT * FROM sop_checks WHERE experiment_code=? ORDER BY checked_at", (selected,))
        if not checks.empty:
            checks["status"] = checks["completed"].apply(lambda x: "Complete" if x else "Not confirmed")
            st.dataframe(checks[["step","status","checked_by","checked_at","notes"]], use_container_width=True, hide_index=True)
            pending = int((checks["completed"]==0).sum())
            if pending:
                st.warning(f"{pending} step(s) are not confirmed. This is a recordkeeping flag, not proof that the step was skipped.")
            else:
                st.success("All recorded checklist steps are marked complete.")

# -------------------- Machine data --------------------
elif page == "Machine Data":
    st.title("Machine data & timestamped readings")
    st.write("Upload a CSV with columns: experiment_code, machine_name, metric, value, unit, recorded_at, threshold_min, threshold_max.")
    uploaded = st.file_uploader("Import machine readings CSV", type=["csv"])
    if uploaded is not None:
        try:
            df = pd.read_csv(uploaded)
            required = ["experiment_code","machine_name","metric","value","unit","recorded_at","threshold_min","threshold_max"]
            missing = [c for c in required if c not in df.columns]
            if missing:
                st.error("Missing columns: " + ", ".join(missing))
            else:
                st.dataframe(df.head(10), use_container_width=True)
                if st.button("Import these readings", type="primary"):
                    with connect() as con:
                        df[required].to_sql("machine_readings", con, if_exists="append", index=False)
                    st.success(f"Imported {len(df)} readings.")
                    st.rerun()
        except Exception as ex:
            st.error(f"Could not read CSV: {ex}")
    st.divider()
    readings = query_df("SELECT * FROM machine_readings ORDER BY recorded_at DESC")
    if not readings.empty:
        a,b = st.columns(2)
        chosen_exp = a.selectbox("Filter by experiment", ["All"]+sorted(readings["experiment_code"].dropna().unique().tolist()))
        chosen_metric = b.selectbox("Metric", sorted(readings["metric"].dropna().unique().tolist()))
        view = readings[readings["metric"]==chosen_metric]
        if chosen_exp != "All":
            view = view[view["experiment_code"]==chosen_exp]
        view = view.sort_values("recorded_at")
        view["flag"] = (view["value"] < view["threshold_min"]) | (view["value"] > view["threshold_max"])
        fig = px.line(view, x="recorded_at", y="value", color="machine_name", markers=True,
                      title=f"{chosen_metric} over time")
        st.plotly_chart(fig, use_container_width=True)
        flagged = view[view["flag"]]
        st.markdown("#### Threshold flags")
        if flagged.empty:
            st.success("No out-of-range values in this filtered view.")
        else:
            st.dataframe(flagged[["experiment_code","machine_name","metric","value","unit","recorded_at","threshold_min","threshold_max"]], use_container_width=True, hide_index=True)
            if st.button("Create investigation events for these flags"):
                for _, r in flagged.iterrows():
                    desc = f"{r['machine_name']} {r['metric']}={r['value']} {r['unit']} at {r['recorded_at']} (configured range {r['threshold_min']}–{r['threshold_max']})"
                    add_event(r["experiment_code"],"Machine reading outside configured range",desc,"High","Machine telemetry",str(r["recorded_at"]))
                st.success("Investigation events created.")
                st.rerun()
        st.download_button("Download readings as CSV", readings.to_csv(index=False), "labtrace_machine_readings.csv", "text/csv")
    else:
        st.info("No machine readings yet. Import a CSV to begin.")

# -------------------- Investigation timeline --------------------
elif page == "Investigation Timeline":
    st.title("Investigation timeline")
    events = query_df("SELECT * FROM events ORDER BY event_time DESC")
    if not events.empty:
        filter_codes = ["All"] + sorted([x for x in events["experiment_code"].dropna().unique().tolist()])
        selected = st.selectbox("Experiment filter", filter_codes)
        if selected != "All":
            events = events[events["experiment_code"]==selected]
        events = events.sort_values("event_time", ascending=False)
        for _, ev in events.iterrows():
            severity = ev["severity"]
            line = f"**{ev['event_time']} · {ev['experiment_code'] or 'General'} · {ev['event_type']}**"
            body = f"{ev['description']}  \nSource: {ev['source']} · Severity: {severity}"
            if severity in ("High","Critical"):
                st.error(line + "\n\n" + body)
            elif severity == "Warning":
                st.warning(line + "\n\n" + body)
            else:
                st.info(line + "\n\n" + body)
    else:
        st.info("No events recorded yet.")
    st.divider()
    st.markdown("#### Add an investigation note")
    with st.form("investigation_note"):
        code = st.selectbox("Experiment", ["General"]+codes) if codes else "General"
        note = st.text_area("Observation / hypothesis / follow-up")
        if st.form_submit_button("Add note"):
            if note.strip():
                add_event(None if code=="General" else code,"Investigation note",note,"Info","Human reviewer")
                st.success("Note added to timeline.")
                st.rerun()
            else:
                st.error("Enter a note.")
    st.caption("Flags are leads for human review, not proof of root cause or individual non-compliance.")

st.sidebar.divider()
st.sidebar.caption("LabTrace AI • Prototype build")
