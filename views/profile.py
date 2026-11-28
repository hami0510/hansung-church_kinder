import streamlit as st

from utils.db import fetch, fetch_where, upsert
from utils.profile import CLASS_OTHER, ROLE_LEAD, ROLE_OTHER, SPROUT, check_profile, class_slots, show_phone, slot_label

st.title("내 정보")
login = st.session_state.get("login")
if not login:
    st.info("카카오로 로그인한 뒤 입력할 수 있습니다.")
    st.stop()

if st.session_state.pop("profile_saved", False):
    st.success("저장했습니다.")
st.caption("승인 확인용입니다. 관리자만 볼 수 있습니다.")

class_options = [slot_label(s) for s in class_slots(fetch("roster_members"), fetch("roster_classes"))] + [SPROUT, CLASS_OTHER]

saved = fetch_where("teacher_profiles", user_id=login["user_id"])
cur = saved.iloc[0].to_dict() if not saved.empty else {}
cur_role = cur.get("role_title", "")
role_choices = [*ROLE_LEAD, ROLE_OTHER]

name = st.text_input("실명", value=cur.get("real_name", ""), max_chars=30)
phone = st.text_input("휴대폰 번호", value=show_phone(cur["phone"]) if cur else "", placeholder="010-1234-5678")
class_label = st.selectbox("섬기는 반", class_options,
                           index=class_options.index(cur["class_label"]) if cur.get("class_label") in class_options else 0)
role_pick = st.selectbox("맡은 역할", role_choices,
                         index=role_choices.index(cur_role) if cur_role in ROLE_LEAD else (len(ROLE_LEAD) if cur_role else 0))
role_text = ""
if role_pick == ROLE_OTHER:
    role_text = st.text_input("역할 직접 입력", value=cur_role if cur_role not in ROLE_LEAD else "",
                              placeholder="예: 총무, 부장, 스탭", max_chars=20)

if st.button("저장", type="primary", width="stretch"):
    row, error = check_profile(name, phone, class_label, role_pick, role_text, class_options)
    if error:
        st.error(error)
    else:
        try:
            upsert("teacher_profiles", [{"user_id": login["user_id"], **row}], "user_id")
        except Exception:
            st.error("저장하지 못했습니다. 잠시 뒤 다시 시도해 주세요.")
        else:
            st.session_state["profile_saved"] = True
            st.rerun()
