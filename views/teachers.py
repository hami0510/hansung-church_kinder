import streamlit as st

from utils.db import delete_where, fetch, get_client, upsert
from utils.profile import class_slots, show_phone, slot_label

st.title("교사 관리")
if st.session_state.get("role") != "admin":
    st.stop()
if "flash" in st.session_state:
    st.success(st.session_state.pop("flash"))

try:
    kakao_users = [u for u in get_client().auth.admin.list_users(per_page=1000)
                   if (u.app_metadata or {}).get("provider") == "kakao"]
except Exception:
    st.error("카카오로 로그인한 선생님 목록을 불러오지 못했습니다.")
    st.stop()

staff = fetch("staff")
assign = fetch("class_assignments")
profiles = fetch("teacher_profiles")
role_of = dict(zip(staff["user_id"], staff["role"])) if not staff.empty else {}
profile_of = {r["user_id"]: r for r in profiles.to_dict("records")}
nick = {u.id: (u.user_metadata or {}).get("full_name") or (u.user_metadata or {}).get("name") or "이름 없음"
        for u in kakao_users}
name = {u: profile_of[u]["real_name"] if u in profile_of else n for u, n in nick.items()}
slots = class_slots(fetch("roster_members"), fetch("roster_classes"), assign)
rows = assign.to_dict("records") if not assign.empty else []


def who(slot, position):
    return ", ".join(name.get(r["user_id"], "알 수 없음") for r in rows
                     if (r["part"], r["grade"], r["class_no"]) == slot and r["position"] == position) or "-"


st.dataframe([{"반": slot_label(s), "담임": who(s, "담임"), "부담임": who(s, "부담임")} for s in slots],
             hide_index=True, width="stretch")

candidates = [u for u in nick if role_of.get(u) != "admin"]
if not candidates:
    st.caption("관리할 선생님이 없습니다. 선생님이 카카오로 한 번 로그인하면 여기에 나옵니다.")
    st.stop()
waiting = sum(u not in role_of for u in candidates)
if waiting:
    st.info(f"승인 대기 {waiting}명")

uid = st.selectbox("선생님", candidates, key="ta_user",
                   format_func=lambda u: (f"{name[u]} ({nick[u]})" if u in profile_of else f"{nick[u]} (정보 미입력)")
                   + {"teacher": "", "unassigned": " · 미배정"}.get(role_of.get(u), " · 승인 대기"))
if uid in profile_of:
    p = profile_of[uid]
    st.caption(f"{show_phone(p['phone'])} · 섬기는 반 {p['class_label']} · 역할 {p['role_title']}")
pending = uid not in role_of
current = {(r["part"], r["grade"], r["class_no"]): r["position"] for r in rows if r["user_id"] == uid}

with st.form(f"ta_form_{uid}"):
    lead = st.multiselect("담임 반", slots, format_func=slot_label,
                          default=[s for s, p in current.items() if p == "담임"])
    sub = st.multiselect("부담임 반", slots, format_func=slot_label,
                         default=[s for s, p in current.items() if p == "부담임"])
    unassigned = st.checkbox("미배정 (출석부를 볼 수 없음)", value=role_of.get(uid) == "unassigned")
    saved = st.form_submit_button("승인" if pending else "저장", type="primary", width="stretch")
st.caption("저장하면 선생님의 배정이 결정됩니다. 스탭, 총무 등 반이 없는 선생님은 비워 두고 승인해 주세요. "
           "올해 섬기지 않는 선생님은 미배정을 켜 주세요.")

if saved:
    if set(lead) & set(sub):
        st.error("같은 반을 담임과 부담임에 함께 넣을 수 없습니다.")
        st.stop()
    if unassigned and (lead or sub):
        st.error("미배정을 끄거나 담당 반을 비워 주세요.")
        st.stop()
    wanted = {s: "담임" for s in lead} | {s: "부담임" for s in sub}
    role = "unassigned" if unassigned else "teacher"
    if role_of.get(uid) != role:
        upsert("staff", [{"user_id": uid, "role": role}], "user_id")
    for part, grade, no in current.keys() - wanted.keys():
        delete_where("class_assignments", user_id=uid, part=part, grade=grade, class_no=no)
    changed = [{"user_id": uid, "part": s[0], "grade": s[1], "class_no": s[2], "position": pos}
               for s, pos in wanted.items() if current.get(s) != pos]
    if changed:
        upsert("class_assignments", changed, "user_id,part,grade,class_no")
    st.session_state["flash"] = f"{name[uid]} 선생님을 {'승인했습니다' if pending else '저장했습니다'}."
    st.rerun()
