from datetime import date
from io import BytesIO

import pandas as pd

from utils.talent import changed_rows, in_period, scores, to_excel

LOG = pd.DataFrame([
    {"member_id": "a", "sunday_date": "2027-01-03", "recite": True, "family": False, "visit": 1, "evangel": 0, "etc_points": 5},
    {"member_id": "a", "sunday_date": "2027-01-31", "recite": None, "family": True, "visit": 0, "evangel": 1, "etc_points": 0},
    {"member_id": "a", "sunday_date": "2027-02-07", "recite": True, "family": True, "visit": 0, "evangel": 0, "etc_points": 0}])
ATTENDANCE = pd.DataFrame([
    {"member_id": "a", "sunday_date": "2027-01-03", "present": True},
    {"member_id": "a", "sunday_date": "2027-01-10", "present": False},
    {"member_id": "z", "sunday_date": "2027-01-03", "present": True}])


def test_scores_by_month():
    month = date(2027, 1, 1), date(2027, 1, 31)
    out = scores(["a", "b"], in_period(ATTENDANCE, *month), in_period(LOG, *month))
    assert out.loc["a"].to_dict() == {"출석": 10, "암송": 10, "가정예배": 10, "전도(방문)": 10,
                                      "전도(등록)": 30, "기타": 5, "합계": 75}
    assert out.at["b", "합계"] == 0
    assert list(out.index) == ["a", "b"]


def test_scores_without_records():
    assert scores(["a"], pd.DataFrame(), pd.DataFrame()).at["a", "합계"] == 0


def test_only_changed_cells_are_saved():
    rows = changed_rows({"1": {"암송": True}, "0": {"기타": None, "기타 이유": " 봉사 "}}, ["a", "b"], "2027-01-03", {"by": "x"})
    assert rows == [{"member_id": "b", "sunday_date": "2027-01-03", "recite": True, "by": "x"},
                    {"member_id": "a", "sunday_date": "2027-01-03", "etc_points": 0, "etc_reason": "봉사", "by": "x"}]


def test_fetch_period_reads_every_page(monkeypatch):
    import utils.db as db

    class Query:
        data = [{"member_id": "a", "n": i} for i in range(1234)]
        count = 1234

        def __getattr__(self, _):
            return lambda *args, **kwargs: self

        def range(self, start, end):
            self.page = start, min(end + 1, start + 500)
            return self

        def execute(self):
            return type("Page", (), {"data": Query.data[slice(*self.page)], "count": Query.count})

    monkeypatch.setattr(db, "get_client", Query)
    assert list(db.fetch_period("t", "2027-01-01", "2027-12-31", ["a"])["n"]) == list(range(1234))


def test_excel_keeps_korean_numbers_and_text():
    table = pd.DataFrame([{"이름": "가가", "합계": 75, "기타 이유": "=1+1"}])
    out = pd.read_excel(BytesIO(to_excel(table, "1월 1부")), sheet_name="1월 1부")
    assert out.to_dict("records") == table.to_dict("records")
