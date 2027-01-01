from utils.profile import ROLE_OTHER, check_profile, clean_phone, show_phone

OPTS = ["1부 해피 1반", "새싹반", "기타(스탭 등)"]


def ok(**kw):
    args = dict(name="홍길동", phone="010-1234-5678", class_label="1부 해피 1반",
                role_pick="담임", role_text="", class_options=OPTS) | kw
    return check_profile(*args.values())


def test_phone():
    assert clean_phone("010-1234-5678") == "01012345678"
    assert clean_phone(" 010 123 4567 ") == "0101234567"
    assert clean_phone("02-123-4567") is None
    assert clean_phone("010-12-34") is None
    assert clean_phone("") is None
    assert show_phone("01012345678") == "010-1234-5678"
    assert show_phone("0101234567") == "010-123-4567"


def test_valid():
    row, err = ok()
    assert err is None and row == {"real_name": "홍길동", "phone": "01012345678",
                                   "class_label": "1부 해피 1반", "role_title": "담임"}
    assert ok(role_pick=ROLE_OTHER, role_text=" 총무 ")[0]["role_title"] == "총무"


def test_rejects():
    assert ok(name="  ")[0] is None
    assert ok(name="가" * 31)[0] is None
    assert ok(phone="abc")[0] is None
    assert ok(class_label="3부 없는반")[0] is None
    assert ok(role_pick=ROLE_OTHER, role_text="")[0] is None
    assert ok(role_pick=ROLE_OTHER, role_text="가" * 21)[0] is None
    assert ok(role_pick="아무거나")[0] is None


def test_class_slots():
    import pandas as pd
    from utils.profile import class_slots, slot_label
    members = pd.DataFrame([{"part": "2부", "grade": "홀리", "class_no": 1}, {"part": "1부", "grade": "해피", "class_no": 2},
                            {"part": "1부", "grade": "조이", "class_no": 1}, {"part": "1부", "grade": "새싹", "class_no": None},
                            {"part": "1부", "grade": "담임해피", "class_no": 2}, {"part": "1부", "grade": "해피", "class_no": 2}])
    assigned = pd.DataFrame([{"part": "1부", "grade": "홀리", "class_no": 4}])
    slots = class_slots(members, pd.DataFrame(), assigned)
    assert [slot_label(s) for s in slots] == ["1부 해피 2반", "1부 홀리 4반", "1부 새싹반",
                                             "2부 홀리 1반", "2부 새싹반"]


def test_person_with_two_roles():
    import pandas as pd
    from utils.profile import same_person_ids, teachers_once
    members = pd.DataFrame([{"id": "a", "grade": "담임홀리", "name": "가"}, {"id": "b", "grade": "스탭", "name": "가"},
                            {"id": "c", "grade": "담임해피", "name": "나"}, {"id": "d", "grade": "해피", "name": "가"},
                            {"id": "e", "grade": "홀리", "name": "가"}])
    assert sorted(teachers_once(members)["id"]) == ["b", "c"]
    assert sorted(same_person_ids(members, "a")) == ["a", "b"]
    assert same_person_ids(members, "c") == ["c"]
    assert same_person_ids(members, "d") == ["d"]


def test_teacher_order_keeps_lead_first():
    from utils.profile import teacher_order
    assert teacher_order(["나"], ["다", "가"]) == (["나", "다", "가"], None)
    assert teacher_order([], []) == ([], None)
    for leads, subs in ((["가", "나"], []), ([], ["가"]), (["가"], ["가"])):
        assert teacher_order(leads, subs)[0] is None
