from calendar import monthrange
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

from utils.db import fetch, fetch_period, upsert
from utils.profile import class_slots, slot_label
from utils.talent import SCORE_COLUMNS, changed_rows, in_period, scores, to_excel

KST = ZoneInfo("Asia/Seoul")
GRADES = ["해피", "홀리", "새싹"]

st.title("달란트")
login = st.session_state.get("login") or {}
is_admin = st.session_state.get("role") == "admin"
my_classes = ({(c["part"], c["grade"], int(c["class_no"] or 0)) for c in login.get("classes", [])}
              if st.session_state.get("role") == "teacher" else set())
if not is_admin and not my_classes:
    st.info("담당 반이 있는 선생님과 관리자만 볼 수 있습니다.")
    st.stop()
if "flash" in st.session_state:
    st.success(st.session_state.pop("flash"))

today = datetime.now(KST).date()
last_sunday = today - timedelta(days=(today.weekday() + 1) % 7)
c1, c2 = st.columns(2)
part = c1.radio("부", [p for p in ("1부", "2부") if is_admin or any(c[0] == p for c in my_classes)],
                horizontal=True, key="tl_part")
sunday = c2.date_input("주일 날짜", value=last_sunday, max_value=last_sunday, key="tl_date")
if sunday.weekday() != 6:
    st.warning("주일 날짜를 골라 주세요.")
    st.stop()

members = fetch("roster_members", "sort_no")
if members.empty:
    st.info("출석부에 명단이 없습니다.")
    st.stop()
members = members[(members["part"] == part) & members["grade"].isin(GRADES)].copy()
members["class_no"] = members["class_no"].fillna(0).astype(int)
members["slot"] = list(zip(members["part"], members["grade"], members["class_no"]))
if not is_admin:
    members = members[members["slot"].isin(my_classes)]
if members.empty:
    st.info("이 부에 아이가 없습니다.")
    st.stop()
slots = [s for s in class_slots(members) if s in set(members["slot"])]

try:
    period = date(sunday.year, 1, 1).isoformat(), date(sunday.year, 12, 31).isoformat()
    attendance = fetch_period("roster_attendance", *period, members["id"])
    log = fetch_period("talent_log", *period, members["id"])
    base = fetch("talent_base")
except Exception:
    st.error("달란트 기록을 불러오지 못했습니다. 잠시 뒤 새로고침해 주세요.")
    st.stop()
carried = dict(zip(base["member_id"], base["base_points"].fillna(0).astype(int))) if not base.empty else {}

week_tab, month_tab, *base_tab = st.tabs(["반별 입력", "월 집계"] + (["이월 점수"] if is_admin else []))

with week_tab:
    slot = st.selectbox("반", slots, format_func=slot_label, key="tl_slot")
    kids = members[members["slot"] == slot]
    ids = kids["id"].tolist()
    week_log = in_period(log, sunday, sunday)
    week = scores(ids, in_period(attendance, sunday, sunday), week_log)
    year = scores(ids, attendance, log)["합계"]
    saved = {r["member_id"]: r for r in week_log.to_dict("records")}

    def count(member_id, column):
        value = saved.get(member_id, {}).get(column)
        return 0 if pd.isna(value) else int(value)

    def reason(member_id):
        value = saved.get(member_id, {}).get("etc_reason")
        return value if isinstance(value, str) else ""

    table = pd.DataFrame([{
        "이름": name, "출석": "O" if week.at[i, "출석"] else "-",
        "암송": bool(count(i, "recite")), "가정예배": bool(count(i, "family")),
        "전도(방문)": count(i, "visit"), "전도(등록)": count(i, "evangel"),
        "기타": count(i, "etc_points"), "기타 이유": reason(i),
        "이번 주": week.at[i, "합계"], "총 합계": year[i] + carried.get(i, 0),
    } for i, name in zip(ids, kids["name"])])
    st.caption("출석은 주일 출석부에서 자동으로 들어옵니다. 전도는 명수, 기타는 점수를 적고 저장을 눌러 주세요.")
    editor = f"tl_{sunday}_{'_'.join(map(str, slot))}_{st.session_state.get('tl_version', 0)}"
    with st.form("tl_form"):
        st.data_editor(
            table, hide_index=True, width="stretch", key=editor,
            disabled=["이름", "출석", "이번 주", "총 합계"],
            column_config={
                "이름": st.column_config.TextColumn(pinned=True),
                "출석": st.column_config.TextColumn("출석 10"),
                "암송": st.column_config.CheckboxColumn("암송 10"),
                "가정예배": st.column_config.CheckboxColumn("가정예배 10"),
                "전도(방문)": st.column_config.NumberColumn("방문 10", min_value=0, max_value=50, step=1),
                "전도(등록)": st.column_config.NumberColumn("등록 30", min_value=0, max_value=50, step=1),
                "기타": st.column_config.NumberColumn("기타 점수", min_value=0, max_value=1000, step=1),
                "기타 이유": st.column_config.TextColumn(max_chars=100),
            })
        submitted = st.form_submit_button("저장", type="primary", width="stretch")
    if submitted:
        edited = (st.session_state.get(editor) or {}).get("edited_rows", {})
        stamp = {"updated_by": login.get("name"), "updated_at": datetime.now(KST).isoformat()}
        rows = changed_rows(edited, ids, sunday.isoformat(), stamp)
        try:
            for row in rows:
                upsert("talent_log", row, "member_id,sunday_date")
        except Exception:
            st.error("저장하지 못한 칸이 있습니다. 새로고침해서 확인한 뒤 다시 입력해 주세요.")
            st.stop()
        st.session_state["tl_version"] = st.session_state.get("tl_version", 0) + 1
        st.session_state["flash"] = f"{len(rows)}명의 달란트를 저장했습니다." if rows else "바뀐 내용이 없습니다."
        st.rerun()

with month_tab:
    month = st.selectbox("월", range(1, 13), index=sunday.month - 1, format_func=lambda m: f"{m}월",
                         key="tl_month")
    span = date(sunday.year, month, 1), date(sunday.year, month, monthrange(sunday.year, month)[1])
    month_log = in_period(log, *span)
    result = members[["id", "grade", "name", "slot"]].join(
        scores(members["id"], in_period(attendance, *span), month_log), on="id")
    result["반"] = result["slot"].map(slot_label)
    result["순서"] = result["slot"].map(slots.index)
    result = result.sort_values("순서", kind="stable").rename(columns={"name": "이름"})
    notes = {}
    for r in month_log.to_dict("records"):
        if isinstance(r.get("etc_reason"), str):
            notes.setdefault(r["member_id"], []).append(r["etc_reason"])
    result["기타 이유"] = result["id"].map(lambda i: ", ".join(notes.get(i, [])))
    columns = ["반", "이름", *SCORE_COLUMNS, "합계", "기타 이유"]
    st.download_button("엑셀 파일 받기", to_excel(result[columns], f"{month}월 {part}"),
                       f"달란트_{sunday.year}-{month:02d}_{part}.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                       icon=":material/download:", width="stretch")
    grades = [g for g in GRADES if g in set(result["grade"])]
    for tab, grade in zip(st.tabs(grades), grades):
        with tab:
            shown = result[result["grade"] == grade]
            st.metric(f"{grade} {month}월 합계", int(shown["합계"].sum()))
            st.dataframe(shown[columns], hide_index=True, width="stretch")
            if grade != "새싹":
                st.markdown("**반별 합계**")
                st.dataframe(shown.groupby("반")[[*SCORE_COLUMNS, "합계"]].sum().reset_index(),
                             hide_index=True, width="stretch")

if is_admin:
    with base_tab[0]:
        st.caption("앱을 쓰기 전에 모은 점수를 아이별로 입력합니다. 총 합계에만 더해집니다.")
        base_slot = st.selectbox("반", slots, format_func=slot_label, key="tl_base_slot")
        with st.form(f"tl_base_{'_'.join(map(str, base_slot))}"):
            values = [{"member_id": k.id, "base_points": int(st.number_input(
                k.name, min_value=0, step=10, value=carried.get(k.id, 0), key=f"b_{k.id}")),
                "updated_at": datetime.now(KST).isoformat()}
                for k in members[members["slot"] == base_slot][["id", "name"]].itertuples(index=False)]
            base_saved = st.form_submit_button("이월 점수 저장", type="primary", width="stretch")
        if base_saved:
            upsert("talent_base", values, "member_id")
            st.session_state["flash"] = "이월 점수를 저장했습니다."
            st.rerun()
