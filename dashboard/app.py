"""CarePoint | local operational intelligence. Run via python -m streamlit run dashboard/app.py."""

import os
from base64 import b64encode
from datetime import date
from html import escape
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from mysql.connector import Error

from src.reconciliation.analytics import REPORTS, connect, filters, frame, report

st.set_page_config(page_title="CarePoint • Operations", page_icon="✚", layout="wide")
st.html("""
<style>
[data-testid="stHeader"] {background:transparent;height:0}
[data-testid="stToolbar"] {display:none}
.stApp {background:#f4f7fa;color:#132f46}
.stMainBlockContainer {max-width:1520px;padding:24px 3.5% 50px}
div[data-testid="stVerticalBlock"] {gap:14px}
[data-testid="stColumn"] [data-testid="stVerticalBlock"]:has([data-testid="stPlotlyChart"]) {background:white;border-radius:14px}
.logo {display:flex;align-items:center;font-weight:750;font-size:23px;letter-spacing:-.9px;gap:11px}
.logo span {font-size:13px;letter-spacing:.2px;color:#64768a;font-weight:500;border-left:1px solid #cfdae3;padding-left:15px;margin-left:5px}
.top {display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px}
.status {font-size:12px;color:#53687d;font-weight:500;display:flex;align-items:center;gap:14px;flex-wrap:wrap}
.badge {color:#037567;background:#d9f4ec;padding:5px 10px;border-radius:7px;font-weight:650}
.review {color:#8c4a0d;background:#ffedcc}
div[data-baseweb="radio"]{background:transparent}
div[role="radiogroup"] {gap:24px;border-bottom:1px solid #dce4ea;margin-top:6px}
div[role="radiogroup"] label {padding:5px 1px 11px;margin:0}

div[role="radiogroup"] label p{font-weight:600;color:#687d91;font-size:14px}
div[role="radiogroup"] label:has(input:checked){box-shadow:inset 0 -3px #00897c}
div[role="radiogroup"] label:has(input:checked) p {color:#00786e}
div[role="radiogroup"] label:focus-within{outline:2px solid #94ceca}
.title{font-weight:730;font-size:29px;letter-spacing:-1px;line-height:1.25}
.sub{color:#60758a;font-size:13px;margin-top:3px}
.tiles{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:12px;margin:3px 0}
.tile, [data-testid="stVerticalBlock"]:has(> div > div > div .chartname):not(:has(.title)), [data-testid="stVerticalBlockBorderWrapper"],.panel {
 background:white;border:1px solid #e1e8ee;border-radius:15px;box-shadow:0 2px 3px #14334804}
.tile{padding:16px;display:flex;flex-direction:column;gap:5px}
.tile .label{font-weight:550;letter-spacing:-.1px;color:#516980;font-size:13px}
.tile b{font-size:clamp(23px,2.1vw,34px);font-variant-numeric:tabular-nums;letter-spacing:-1px;line-height:1.3}
.tile small{color:#6a7d8e;font-size:12px}
.ic{width:32px;height:32px;display:grid;place-items:center;border-radius:10px;margin-bottom:4px}
.panel{padding:18px 20px;overflow-x:auto}
.chartname{font-weight:680;font-size:17px;letter-spacing:-.35px}
.depts{width:100%;font-size:13px;border-collapse:collapse;margin-top:10px;white-space:nowrap}
.depts td,.depts th{text-align:right;padding:11px 12px;border:0;border-bottom:1px solid #eaf0f4;font-variant-numeric:tabular-nums}
.depts th{font-size:12px;color:#5b7186;background:#f6f9fc;font-weight:600}
.depts td:first-child,.depts th:first-child{text-align:left;padding-left:9px;font-weight:600}
.bar{display:inline-block;background:#e5f5f2;border-radius:4px;height:7px;width:80px;margin-right:12px}
.bar i{display:block;background:#10a69a;height:100%;border-radius:4px}
@media(max-width:1100px){.tiles{grid-template-columns:repeat(3,1fr)}}
@media(max-width:650px){.tiles{grid-template-columns:repeat(2,1fr)}.logo span{display:none}div[role="radiogroup"]{gap:10px}}
</style>""")

TEAL = "#008e83"
BLUE = "#4075d6"
ICONS = [
    "M5 5h14v15H5z M5 10h14 M9 3v4m6-4v4 M9 14h2m2 0h2",
    "M4 12a8 8 0 1 0 16 0a8 8 0 1 0 -16 0 M8 12l3 3 5-6",
    "M4 12a8 8 0 1 0 16 0a8 8 0 1 0 -16 0 M12 7v5l3 2",
    "M9 3h6 M10 3v6L4 19q0 2 2 2h12q2 0 2-2L14 9V3 M8 14h8",
    "M4 6h16v13H4z M4 10h16 M8 15h4",
    "M4 19L19 4 M5 7a2 2 0 1 0 4 0a2 2 0 1 0 -4 0 M15 17a2 2 0 1 0 4 0a2 2 0 1 0 -4 0",
]


def title(name, subtitle):
    st.html(f'<div class="title">{name}</div><div class="sub">{subtitle}</div>')


def ratio(a, b):
    return f"{100 * a / b:.1f}%" if b else "—"


def header(db):
    last = frame(
        db,
        """SELECT run_id,end_time FROM etl_run_control WHERE status='SUCCESS'
        AND end_time IS NOT NULL ORDER BY end_time DESC,run_control_key DESC LIMIT 1""",
    )
    dq = frame(
        db,
        """WITH latest AS (SELECT *,ROW_NUMBER() OVER(PARTITION BY source_name ORDER BY
        checked_at DESC,quality_key DESC) n FROM data_quality_results)
        SELECT source_name,run_id,quality_status,critical_errors,warning_count FROM latest WHERE n=1""",
    )
    quality = next(
        (x for x in ["FAIL", "WARNING", "PASS"] if x in set(dq.quality_status)),
        "UNKNOWN",
    )
    pub = frame(
        db,
        """WITH latest AS (SELECT *,ROW_NUMBER() OVER(PARTITION BY dataset_name
        ORDER BY updated_at DESC,publication_key DESC) n FROM publication_status)
        SELECT dataset_name,publication_status FROM latest WHERE n=1""",
    )
    blocked = quality == "FAIL" or any(pub.publication_status != "PUBLISHED")
    fresh = (
        "No successful load"
        if last.empty
        else f"Last ETL success &nbsp; {escape(last.run_id.iloc[0])} · {last.end_time.iloc[0]:%d %b %Y, %H:%M}"
    )
    mode = (
        "Synthetic demo"
        if os.environ["DB_NAME"] == "carepoint_shreya_demo"
        else "Warehouse preview"
    )
    st.html(f"""<div class="top"><div class="logo"><div style="background:#00877c;color:white;width:36px;border-radius:11px;text-align:center;font-size:26px;line-height:36px">✚</div>    CarePoint <span>Hospital operations</span></div>
    <div class="status">{mode} &nbsp; · &nbsp; {fresh}
    <div class="badge {"review" if quality != "PASS" else ""}">Quality · {quality}</div></div></div>""")
    return dq, blocked


def trends(series, names, colors, bars=False):
    fig = go.Figure()
    for col, name, color in zip(series.columns, names, colors):
        if bars:
            fig.add_bar(x=series.index, y=series[col], marker_color=color, name=name)
        else:
            fig.add_scatter(
                x=series.index,
                y=series[col],
                mode="lines+markers",
                line=dict(width=2.6, color=color),
                marker=dict(size=5),
                name=name,
            )
    fig.update_layout(
        height=245,
        margin=dict(l=0, r=10, t=2, b=0),
        template="plotly_white",
        hovermode="x unified",
        font=dict(size=12, color="#627990", family="Arial"),
        legend=dict(orientation="h", yanchor="bottom", y=1.03, x=0),
        bargap=0.24,
    )
    fig.update_xaxes(showgrid=False, tickformat="%d %b", nticks=6)
    fig.update_yaxes(gridcolor="#ebf0f5", zeroline=False, rangemode="tozero")
    st.plotly_chart(fig, theme=None, config={"displayModeBar": False})


def overview(db):
    score = report(db, 12)
    if score.empty:
        st.info("Load departments into the warehouse to display the scorecard.")
        return
    s = score.sum(numeric_only=True)
    wait = f"{s.wait_sum / s.timed:.1f}" if s.timed else "—"
    cards = [
        (
            "Appointments",
            f"{s.appointments:,.0f}",
            ratio(s.missed, s.appointments) + " missed",
            BLUE,
        ),
        (
            "Completed visits",
            f"{s.completed:,.0f}",
            f"{s.visits:,.0f} total visits",
            TEAL,
        ),
        ("Avg. wait", wait, "Minutes to consult", "#7652c2"),
        ("Pending labs", f"{s.pending:,.0f}", f"{s.labs:,.0f} orders", "#c37a19"),
        (
            "Net billed",
            f"₹{s.net_revenue / 1e6:,.2f}M"
            if s.net_revenue >= 1e6
            else f"₹{s.net_revenue:,.0f}",
            "After discounts",
            BLUE,
        ),
        (
            "Collection rate",
            ratio(s.collected, s.net_revenue),
            "Successful payments",
            TEAL,
        ),
    ]
    tiles = ""
    for path, (name, value, hint, color) in zip(ICONS, cards):
        icon = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" fill="none"><path d="{path}"/></svg>'
        image = b64encode(icon.encode()).decode()
        tiles += f"""<div class="tile"><div class="ic" style="background:{color}13 url(data:image/svg+xml;base64,{image}) center/22px no-repeat"></div>
        <div class="label">{name}</div><b>{value}</b><small>{hint}</small></div>"""
    st.html('<div class="tiles">' + tiles + "</div>")
    a = report(db, 1).groupby("day_key").appointments.sum()
    v = (
        frame(
            db,
            """SELECT DATE(checkin_time) day_key,COUNT(*) completed FROM visit
    WHERE visit_status='COMPLETED' AND checkin_time>=@from_day AND checkin_time<@to_day+INTERVAL 1 DAY
    AND (@dept IS NULL OR department_key=@dept) GROUP BY day_key""",
        )
        .set_index("day_key")
        .completed
    )
    b = report(db, 8).groupby("bill_date")[["net_revenue", "collected"]].sum()
    left, right = st.columns(2)
    with left.container(border=True):
        st.html('<div class="chartname">Daily patient flow</div>')
        if a.empty and v.empty:
            st.caption("No appointments or completed visits in this period.")
        else:
            trends(
                pd.concat([a, v], axis=1).fillna(0).sort_index(),
                ["Appointments", "Completed visits"],
                [BLUE, TEAL],
            )
    with right.container(border=True):
        st.html('<div class="chartname">Billing and collections · ₹</div>')
        if b.empty:
            st.caption("No billing activity in this period.")
        else:
            trends(b, ["Net billed", "Collected by bill date"], ["#a9c4f6", TEAL], True)
    rows = ""
    for r in score.itertuples():
        pct = r.appointments / max(score.appointments.max(), 1) * 100
        waiting = f"{r.wait_sum / r.timed:.1f} min" if r.timed else "—"
        rows += f"""<tr><td>{escape(r.department_name)}</td><td><span class="bar"><i style="width:{pct}%"></i></span>
        {r.appointments:,}</td><td>{r.completed:,.0f}</td><td>{waiting}</td><td>{r.pending:,.0f}</td>
        <td>{r.rx_exceptions:,.0f}</td><td>₹{r.net_revenue:,.2f}</td><td>{ratio(r.collected, r.net_revenue)}</td></tr>"""
    st.html(
        """<div class="panel"><div class="chartname">Department comparison</div><table class="depts">
    <tr><th>Department</th><th>Appointments</th><th>Completed</th><th>Avg. wait</th><th>Pending labs</th>
    <th>Rx exceptions</th><th>Net billed</th><th>Collection</th></tr>"""
        + rows
        + "</table></div>"
    )


def table(data, name):
    st.caption(f"{len(data):,} records")
    st.dataframe(data, hide_index=True, width="stretch")
    st.download_button(
        "Download CSV", data.to_csv(index=False), name + ".csv", "text/csv"
    )


def main(db):
    dq, blocked = header(db)
    page = st.radio(
        "Section",
        [
            "Overview",
            "Reconciliation",
            "Patient journey",
            "SQL reports",
            "Data quality",
        ],
        horizontal=True,
        label_visibility="collapsed",
    )
    if page == "Data quality":
        title("Data quality", "Latest result per source across the warehouse")
        st.dataframe(dq, hide_index=True, width="stretch")
        st.subheader("Quarantine register")
        table(
            frame(
                db,
                """SELECT source_name,source_record_id,reason_code,severity,resolution_status,run_id
            FROM quarantine_records ORDER BY quarantine_key DESC""",
            ),
            "quarantine",
        )
        return
    if blocked:
        st.caption(
            "⚠  Review only · Quality or publication checks failed or are pending. Do not publish these figures."
        )
    if page == "Patient journey":
        title(
            "Patient journey",
            "Full history by canonical ID · Bills and registrations have date precision only.",
        )
        default = frame(db, "SELECT MIN(canonical_patient_id) id FROM patient").id.iloc[
            0
        ]
        key = st.text_input("Canonical patient ID", default or "")
        data = frame(
            db,
            """SELECT event_time,stage,record_id,parent_id,state,department_name,appointment_id,visit_id,source_system
            FROM cp_journey WHERE canonical_patient_id=%s ORDER BY event_time,stage,record_id""",
            (key,),
        )
        table(data, "journey")
        return
    depts = frame(
        db,
        "SELECT department_key,department_name FROM department ORDER BY department_name",
    )
    names = {
        None: "All departments",
        **dict(zip(depts.department_key, depts.department_name)),
    }
    dates = frame(
        db,
        """SELECT MIN(lo) lo, MAX(hi) hi FROM (
        SELECT MIN(DATE(appointment_datetime)) lo, MAX(DATE(appointment_datetime)) hi FROM appointment
        UNION ALL SELECT MIN(DATE(checkin_time)),MAX(DATE(checkin_time)) FROM visit
        UNION ALL SELECT MIN(bill_date),MAX(bill_date) FROM bill
        UNION ALL SELECT MIN(DATE(ordered_at)),MAX(DATE(ordered_at)) FROM lab_order
        UNION ALL SELECT MIN(DATE(prescribed_at)),MAX(DATE(prescribed_at)) FROM prescription
        UNION ALL SELECT MIN(DATE(admitted_at)),MAX(DATE(admitted_at)) FROM admission) days_all""",
    ).iloc[0]
    h, d, t, refresh = st.columns([4, 2.2, 2.6, 1], vertical_alignment="center")
    with h:
        title(
            "Operations overview" if page == "Overview" else page,
            "CarePoint Multi-Specialty Hospital Network",
        )
    dept = d.selectbox(
        "Department", list(names), format_func=names.get, label_visibility="collapsed"
    )
    period = t.date_input(
        "Reporting period",
        (dates.lo or date.today(), dates.hi or date.today()),
        format="DD/MM/YYYY",
        label_visibility="collapsed",
    )
    refresh.button("Refresh", width="stretch")
    if len(period) != 2:
        st.info("Choose the end of the reporting period.")
        return
    filters(db, *period, dept)
    if page == "Overview":
        overview(db)
    elif page == "Reconciliation":
        mode = st.selectbox(
            "Review", ["Bills", "Pharmacy", "Journey exceptions", "Collection lineage"]
        )
        if mode in ("Bills", "Pharmacy"):
            data = report(db, 9 if mode == "Bills" else 7)
            field = data.columns[-1]
            chosen = st.multiselect("Status", sorted(data[field].unique()))
            if chosen:
                data = data[data[field].isin(chosen)]
            if mode == "Bills":
                st.caption(
                    "Positive balances are due. Negative balances indicate overpayment."
                )
        elif mode == "Journey exceptions":
            data = frame(
                db,
                """SELECT * FROM cp_exceptions WHERE event_time>=@from_day
            AND event_time<@to_day+INTERVAL 1 DAY AND (@dept IS NULL OR department_key=@dept) ORDER BY event_time""",
            )
            st.caption(
                "Includes cancellations, walk-ins and open stays. See Data quality for rejected inputs."
            )
        else:
            data = frame(
                db,
                """SELECT * FROM cp_collection_lineage WHERE bill_date BETWEEN @from_day AND @to_day
                AND (@dept IS NULL OR department_key=@dept) ORDER BY bill_date,payment_id""",
            )
            st.caption(
                "Successful payments by bill date. A blank run ID means no unique successful writer was recorded."
            )
        table(data, mode)
    else:
        n = st.selectbox(
            "Report", list(REPORTS), format_func=lambda i: f"{i:02}  {REPORTS[i][0]}"
        )
        if n == 6:
            hours = st.number_input("Overdue after (hours)", 1, 720, 24)
            filters(db, *period, dept, hours)
        with st.expander("View SQL"):
            st.code(REPORTS[n][1], language="sql")
        table(report(db, n), f"report_{n:02}")


try:
    with connect() as db:
        db.start_transaction(readonly=True, consistent_snapshot=True)
        main(db)
except (Error, KeyError) as exc:
    st.error(
        f"Warehouse unavailable ({getattr(exc, 'errno', 'configuration')}). Check .env and install the analytics views. See docs/Shreya.md."
    )
