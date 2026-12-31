from __future__ import annotations

from datetime import date
import calendar
import html
import pandas as pd
from storage import COLUMNS

MORNING_EXERCISES = ["Stretching", "Plank Training"]
NIGHT_EXERCISES = ["Journaling", "Squat Training"]


def upsert_routine(
    df: pd.DataFrame,
    target_date: date,
    time_of_day: str,
    exercises: list[str],
    note: str = "",
) -> pd.DataFrame:
    label = " / ".join(exercises)
    if note.strip():
        label = f"{label} ({note.strip()})"

    kept = df[~((df["Date"] == target_date) & (df["TimeOfDay"] == time_of_day))] if not df.empty else df
    new_row = pd.DataFrame([[target_date, time_of_day, label]], columns=COLUMNS)
    return pd.concat([kept, new_row], ignore_index=True)


def calculate_streak(df: pd.DataFrame, today: date | None = None) -> int:
    if df.empty:
        return 0
    today = today or date.today()
    dates = sorted(df["Date"].dropna().unique(), reverse=True)
    if not dates:
        return 0

    yesterday = date.fromordinal(today.toordinal() - 1)
    if dates[0] not in (today, yesterday):
        return 0

    streak = 0
    expected = dates[0]
    for d in dates:
        if d != expected:
            break
        streak += 1
        expected = date.fromordinal(expected.toordinal() - 1)
    return streak


def _shift_month(year: int, month: int, delta: int) -> tuple[int, int]:
    idx = year * 12 + (month - 1) + delta
    return idx // 12, (idx % 12) + 1


def _cell_style(periods: set[str], is_today: bool) -> tuple[str, str, str]:
    has_m, has_n = "Morning" in periods, "Night" in periods
    if "Daily" in periods:
        badge, bg, fg = "🧘", "#dcfce7", "#166534"
    elif has_m and has_n:
        badge, bg, fg = "🌅🌙", "#dcfce7", "#166534"
    elif has_m:
        badge, bg, fg = "🌅", "#fef3c7", "#92400e"
    elif has_n:
        badge, bg, fg = "🌙", "#dbeafe", "#1e40af"
    else:
        badge, bg, fg = "&nbsp;", "#ffffff", "#222222"
    border = "2px solid #2563eb" if is_today else "1px solid #e5e7eb"
    return badge, bg, f"background:{bg};color:{fg};border:{border};"


def _month_table_html(year: int, month: int, status_map: dict[date, set[str]], today: date) -> str:
    weeks = calendar.Calendar(firstweekday=calendar.SUNDAY).monthdayscalendar(year, month)
    headers = "".join(
        f"<th style='padding:5px 4px;border:1px solid #5c677d;font-size:11px;background:#f1f5f9;color:#475569;'>{h}</th>"
        for h in ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
    )
    rows = []
    for week in weeks:
        tds = []
        for day in week:
            if day == 0:
                tds.append("<td style='padding:6px 4px;border:1px solid #5c677d;background:#f8fafc;height:46px;'></td>")
                continue
            d = date(year, month, day)
            badge, _, style = _cell_style(status_map.get(d, set()), d == today)
            tds.append(
                f"<td style='{style}padding:5px 4px;height:46px;width:38px;vertical-align:top;'>"
                f"<div style='font-size:11px;font-weight:bold;'>{day}</div>"
                f"<div style='font-size:10px;line-height:1.1;margin-top:2px;'>{badge}</div></td>"
            )
        rows.append("<tr>" + "".join(tds) + "</tr>")

    return (
        "<div style='flex:0 0 auto;width:min(420px,100%);background:#ffffff;color:#0f172a;border:1px solid #e5e7eb;border-radius:16px;padding:12px;box-shadow:0 4px 18px rgba(15,23,42,.06);'>"
        f"<div style='text-align:center;font-weight:bold;font-size:13px;margin-bottom:6px;'>{html.escape(f'{month}, {year}')}</div>"
        f"<table style='border-collapse:collapse;text-align:center;width:100%;table-layout:fixed;'>"
        f"<thead><tr>{headers}</tr></thead><tbody>{''.join(rows)}</tbody></table></div>"
    )


def render_calendar_html(df: pd.DataFrame, months_count: int = 3, today: date | None = None) -> str:
    today = today or date.today()
    status_map: dict[date, set[str]] = {}
    if not df.empty:
        for _, r in df.dropna(subset=["Date"]).iterrows():
            status_map.setdefault(r["Date"], set()).add(str(r["TimeOfDay"]))

    # Newest month first: leftmost on desktop, topmost when stacked on mobile.
    months = [_shift_month(today.year, today.month, -i) for i in range(months_count)]
    cards = "".join(_month_table_html(y, m, status_map, today) for y, m in months)
    return (
        "<div style='display:flex;flex-direction:column;gap:14px;align-items:center;"
        f"background:#f8fafc;padding:14px;border-radius:16px;'>{cards}</div>"
    )
