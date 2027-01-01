import re

CLASS_OTHER = "기타(스탭 등)"
SPROUT = "새싹"
ROLE_LEAD = ("담임", "부담임")
ROLE_OTHER = "기타(직접 입력)"
PHONE = re.compile(r"01[016-9]\d{7,8}")
GRADE_ORDER = ("해피", "홀리")
HIDDEN = "숨김"


def _is_teacher_row(members):
    return members["grade"].str.startswith("담임") | (members["grade"] == "스탭")


def teachers_once(members):
    return members[_is_teacher_row(members)].sort_values("grade").drop_duplicates("name", keep="last")


def same_person_ids(members, member_id):
    teachers = members[_is_teacher_row(members)]
    names = teachers.loc[teachers["id"] == member_id, "name"]
    return teachers.loc[teachers["name"].isin(names), "id"].tolist() or [member_id]


def teacher_order(leads, subs):
    if len(leads) > 1:
        return None, "담임은 한 명만 적어 주세요. 나머지는 부담임 칸에 적어 주세요."
    if subs and not leads:
        return None, "담임을 먼저 적어 주세요."
    if set(leads) & set(subs):
        return None, "담임과 부담임에 같은 이름이 있습니다."
    return leads + subs, None


def class_slots(*frames):
    rows = [r for df in frames if not df.empty for r in df.to_dict("records")]
    slots = {(r["part"], r["grade"], int(r["class_no"])) for r in rows
             if r["grade"] in GRADE_ORDER and (r["class_no"] or 0) > 0}
    slots |= {(r["part"], SPROUT, 0) for r in rows}
    order = (*GRADE_ORDER, SPROUT)
    return sorted(slots, key=lambda s: (s[0], order.index(s[1]), s[2]))


def slot_label(slot):
    return f"{slot[0]} 새싹반" if slot[1] == SPROUT else f"{slot[0]} {slot[1]} {slot[2]}반"


def clean_phone(text):
    digits = re.sub(r"[\s-]", "", text or "")
    return digits if PHONE.fullmatch(digits) else None


def show_phone(digits):
    return f"{digits[:3]}-{digits[3:-4]}-{digits[-4:]}"


def check_profile(name, phone, class_label, role_pick, role_text, class_options):
    name = (name or "").strip()
    digits = clean_phone(phone)
    role = (role_text or "").strip() if role_pick == ROLE_OTHER else role_pick
    if not name or len(name) > 30:
        return None, "실명을 30자 이내로 적어 주세요."
    if not digits:
        return None, "휴대폰 번호를 확인해 주세요. 예: 010-1234-5678"
    if class_label not in class_options:
        return None, "섬기는 반을 골라 주세요."
    if role_pick not in (*ROLE_LEAD, ROLE_OTHER) or not role or len(role) > 20:
        return None, "맡은 역할을 20자 이내로 적어 주세요."
    return {"real_name": name, "phone": digits, "class_label": class_label, "role_title": role}, None
