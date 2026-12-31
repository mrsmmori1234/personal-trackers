from datetime import date, datetime
from zoneinfo import ZoneInfo
import streamlit as st

SGT = ZoneInfo("Asia/Singapore")


def today_sgt() -> date:
    return datetime.now(SGT).date()
from storage import is_github_enabled, load_logs, save_logs
from tracker import (
    MORNING_EXERCISES,
    NIGHT_EXERCISES,
    calculate_streak,
    render_calendar_html,
    upsert_routine,
)


def _authenticated() -> bool:
    password = st.secrets.get("app_password", "")
    if not password or st.session_state.get("authed"):
        return True
    entered = st.text_input("Password", type="password")
    if st.button("Unlock"):
        if entered == password:
            st.session_state["authed"] = True
            st.rerun()
        st.error("Invalid password")
    return False


def _routine_column(title: str, time_of_day: str, exercises: list[str]) -> None:
    st.subheader(title)
    checks = [st.checkbox(ex, key=f"{time_of_day}_{ex}") for ex in exercises]
    note = st.text_input("Note", key=f"{time_of_day}_note")
    if st.button(f"Log {time_of_day}", key=f"btn_{time_of_day}", use_container_width=True):
        selected = [ex for ex, checked in zip(exercises, checks) if checked]
        if not selected:
            st.warning(f"Select at least one {time_of_day} exercise.")
            return
        df, sha = load_logs()
        updated = upsert_routine(df, today_sgt(), time_of_day, selected, note)
        save_logs(updated, sha)
        st.rerun()


def main() -> None:
    st.set_page_config(page_title="Exercise Tracker", layout="wide")
    if not _authenticated():
        return

    today = today_sgt()
    df, _ = load_logs()

    st.title(f"Exercise Tracker ({today.isoformat()})")
    st.caption("Storage: GitHub CSV" if is_github_enabled() else "Storage: Local CSV")
    st.metric("Streak", f"{calculate_streak(df, today)} days")

    c1, c2 = st.columns(2)
    with c1:
        _routine_column("Morning", "Morning", MORNING_EXERCISES)
    with c2:
        _routine_column("Night", "Night", NIGHT_EXERCISES)

    months = st.slider("Months", min_value=1, max_value=6, value=3)
    st.markdown(render_calendar_html(df, months_count=months, today=today), unsafe_allow_html=True)


if __name__ == "__main__":
    main()
