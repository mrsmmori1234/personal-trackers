from datetime import date, datetime, timedelta
import hashlib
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


def _auth_token(password: str) -> str:
    return hashlib.sha256(f"exercise-tracker:{password}".encode()).hexdigest()


def _authenticated() -> bool:
    password = st.secrets.get("app_password", "")
    if not password or st.session_state.get("authed"):
        return True
    # Remember this device for 90 days via a cookie holding a hash token,
    # so phones do not need the password every visit.
    from streamlit_cookies_controller import CookieController

    # Bookmark link with token also works (handy on phones).
    if st.query_params.get("k") == _auth_token(password):
        st.session_state["authed"] = True
        return True
    cookies = CookieController()
    if cookies.get("exercise_tracker_auth") == _auth_token(password):
        st.session_state["authed"] = True
        return True
    entered = st.text_input("Password", type="password")
    if st.button("Unlock"):
        if entered == password:
            cookies.set(
                "exercise_tracker_auth",
                _auth_token(password),
                max_age=90 * 24 * 60 * 60,
            )
            st.session_state["authed"] = True
            st.rerun()
        st.error("Invalid password")
    return False


CSS = """
<style>
#MainMenu, footer {visibility: hidden;}
.block-container {max-width: 980px; padding-top: 2rem;}
.hero {background: linear-gradient(120deg,#0f766e,#2563eb); color:#fff;
  border-radius:20px; padding:26px 30px; margin-bottom:18px;
  box-shadow:0 10px 30px rgba(37,99,235,.25);}
.hero h1 {margin:0; font-size:2rem; letter-spacing:.02em;}
.hero p {margin:.35rem 0 0; opacity:.88;}
.chip {display:inline-block; padding:4px 12px; border-radius:999px;
  background:rgba(255,255,255,.18); margin:10px 6px 0 0; font-size:.85rem;}
div[data-testid="stVerticalBlockBorderWrapper"] {border-radius:16px;
  box-shadow:0 4px 18px rgba(15,23,42,.06);}
.stButton > button {border-radius:999px; font-weight:600; padding:.55rem 1rem;}
</style>
"""


def _routine_column(icon: str, title: str, time_of_day: str, exercises: list[str], done: bool) -> None:
    st.subheader(f"{icon} {title}" + ("  ✅" if done else ""))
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
    st.set_page_config(page_title="Exercise Tracker", page_icon="🏃", layout="wide")
    st.markdown(CSS, unsafe_allow_html=True)
    if not _authenticated():
        return

    today = today_sgt()
    df, _ = load_logs()
    _pw = st.secrets.get("app_password", "")
    if _pw and st.query_params.get("k") != _auth_token(_pw):
        with st.expander("📱 携帯用ブックマークリンク（パスワード不要）"):
            st.code(f"?k={_auth_token(_pw)}", language=None)
            st.caption("このURLの末尾に上の文字列を付けたリンクをブックマーク／ホーム画面に追加すると、次からパスワードなしで開けます。")
    done = set(df.loc[df["Date"] == today, "TimeOfDay"]) if not df.empty else set()
    streak = calculate_streak(df, today)

    st.markdown(
        f"""<div class="hero"><h1>🏃 Exercise Tracker</h1>
        <p>{today.strftime('%A, %d %B %Y')} · Singapore</p>
        <span class="chip">🔥 {streak} day streak</span>
        <span class="chip">{'🌅 Morning done' if 'Morning' in done else '🌅 Morning pending'}</span>
        <span class="chip">{'🌙 Night done' if 'Night' in done else '🌙 Night pending'}</span>
        </div>""",
        unsafe_allow_html=True,
    )

    c1, c2 = st.columns(2)
    with c1:
        with st.container(border=True):
            _routine_column("🌅", "Morning", "Morning", MORNING_EXERCISES, "Morning" in done)
    with c2:
        with st.container(border=True):
            _routine_column("🌙", "Night", "Night", NIGHT_EXERCISES, "Night" in done)

    st.subheader("📅 Calendar")
    months = 1
    if not df.empty:
        first = df["Date"].min()
        months = (today.year - first.year) * 12 + (today.month - first.month) + 1
    st.markdown(render_calendar_html(df, months_count=max(months, 1), today=today), unsafe_allow_html=True)


if __name__ == "__main__":
    main()
