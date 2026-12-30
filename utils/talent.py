from io import BytesIO

import pandas as pd

ITEMS = {"recite": ("암송", 10), "family": ("가정예배", 10), "visit": ("전도(방문)", 10),
         "evangel": ("전도(등록)", 30), "etc_points": ("기타", 1)}
FIELDS = {"암송": ("recite", bool), "가정예배": ("family", bool), "전도(방문)": ("visit", int),
          "전도(등록)": ("evangel", int), "기타": ("etc_points", int), "기타 이유": ("etc_reason", str)}
SCORE_COLUMNS = ["출석", *(label for label, _ in ITEMS.values())]


def scores(ids, attendance, log):
    out = pd.DataFrame(0, index=list(ids), columns=SCORE_COLUMNS)
    if not attendance.empty:
        present = attendance[attendance["present"].eq(True)]
        out["출석"] = present.groupby("member_id").size() * 10
    if not log.empty:
        for column, (label, point) in ITEMS.items():
            if column in log:
                out[label] = pd.to_numeric(log[column]).groupby(log["member_id"]).sum() * point
    out = out.reindex(list(ids)).fillna(0).astype(int)
    out["합계"] = out.sum(axis=1)
    return out


def in_period(df, start, end):
    if df.empty:
        return df
    days = pd.to_datetime(df["sunday_date"]).dt.date
    return df[(days >= start) & (days <= end)]


def changed_rows(edited, ids, sunday_iso, stamp):
    rows = []
    for index, changes in edited.items():
        values = {}
        for label, value in changes.items():
            column, kind = FIELDS[label]
            if kind is str:
                values[column] = (value or "").strip()[:100] or None
            else:
                values[column] = kind(value or 0)
        if values:
            rows.append({"member_id": ids[int(index)], "sunday_date": sunday_iso, **values, **stamp})
    return rows


def to_excel(table, sheet):
    out = BytesIO()
    with pd.ExcelWriter(out, engine="openpyxl") as writer:
        table.to_excel(writer, sheet_name=sheet, index=False)
        ws = writer.sheets[sheet]
        ws.freeze_panes = "A2"
        for column in ws.columns:
            ws.column_dimensions[column[0].column_letter].width = 14
            for cell in column:
                if cell.data_type == "f":
                    cell.data_type = "s"
        ws.column_dimensions[column[0].column_letter].width = 40
    return out.getvalue()
