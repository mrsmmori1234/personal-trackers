from datetime import date, datetime
import hashlib
from zoneinfo import ZoneInfo
import streamlit as st

SGT = ZoneInfo("Asia/Singapore")


def today_sgt() -> date:
    return datetime.now(SGT).date()


from storage import load_logs, save_logs
from tracker import (
    MORNING_EXERCISES,
    NIGHT_EXERCISES,
    calculate_streak,
    render_calendar_html,
    upsert_routine,
)

PROFILES = {
    "naoki": {
        "label": "Naoki",
        "password_key": "app_password",
        "file": "exercise.csv",
        "routines": [("🌅", "Morning", "Morning", MORNING_EXERCISES),
                     ("🌙", "Night", "Night", NIGHT_EXERCISES)],
    },
    "hitomi": {
        "label": "Hitomi",
        "password_key": "hitomi_password",
        "file": "exercise_hitomi.csv",
        "routines": [("🧘", "Daily", "Daily", ["Strength Training (5 min)"])],
    },
}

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


def _password(profile: str) -> str:
    key = PROFILES[profile]["password_key"]
    return st.secrets.get(key, "") or st.secrets.get("app_password", "")


def _token(profile: str) -> str:
    return hashlib.sha256(f"exercise-tracker:{profile}:{_password(profile)}".encode()).hexdigest()


def _authenticated() -> str | None:
    if st.session_state.get("profile"):
        return st.session_state["profile"]
    # Bookmark link: ?u=hitomi&k=<token>  (old links without u = naoki)
    u = st.query_params.get("u", "naoki")
    if u in PROFILES and st.query_params.get("k") in (_token(u), _token("naoki") if u == "naoki" else None):
        st.session_state["profile"] = u
        return u
    # Legacy naoki token (pre-profile) still accepted
    legacy = hashlib.sha256(f"exercise-tracker:{_password('naoki')}".encode()).hexdigest()
    if st.query_params.get("k") == legacy:
        st.session_state["profile"] = "naoki"
        return "naoki"
    label = st.radio("User", [p["label"] for p in PROFILES.values()], horizontal=True)
    profile = next(k for k, p in PROFILES.items() if p["label"] == label)
    entered = st.text_input("Password", type="password")
    if st.button("Unlock"):
        if entered and entered == _password(profile):
            st.session_state["profile"] = profile
            st.rerun()
        st.error("Invalid password")
    return None


def _routine_column(profile, icon, title, time_of_day, exercises, done):
    st.subheader(f"{icon} {title}" + ("  ✅" if done else ""))
    checks = [st.checkbox(ex, key=f"{profile}_{time_of_day}_{ex}") for ex in exercises]
    note = st.text_input("Note", key=f"{profile}_{time_of_day}_note")
    if st.button(f"Log {time_of_day}", key=f"btn_{profile}_{time_of_day}", use_container_width=True):
        selected = [ex for ex, c in zip(exercises, checks) if c]
        if not selected:
            st.warning("Select at least one exercise.")
            return
        filename = PROFILES[profile]["file"]
        df, sha = load_logs(filename)
        save_logs(upsert_routine(df, today_sgt(), time_of_day, selected, note), sha, filename)
        st.rerun()


def main() -> None:
    st.set_page_config(page_title="Exercise Tracker", page_icon="🏃", layout="wide")
    st.markdown(CSS, unsafe_allow_html=True)
    profile = _authenticated()
    if not profile:
        return
    cfg = PROFILES[profile]
    today = today_sgt()
    df, _ = load_logs(cfg["file"])
    if st.query_params.get("k") != _token(profile):
        with st.expander("📱 携帯用ブックマークリンク（パスワード不要）"):
            st.code(f"?u={profile}&k={_token(profile)}", language=None)
            st.caption("このURLの末尾に上の文字列を付けたリンクをブックマーク／ホーム画面に追加すると、次からパスワードなしで開けます。")
    done = set(df.loc[df["Date"] == today, "TimeOfDay"]) if not df.empty else set()
    chips = "".join(
        f'<span class="chip">{icon} {title} {"done" if tod in done else "pending"}</span>'
        for icon, title, tod, _ in cfg["routines"])
    st.markdown(
        f"""<div class="hero"><h1>🏃 Exercise Tracker · {cfg['label']}</h1>
        <p>{today.strftime('%A, %d %B %Y')} · Singapore</p>
        <span class="chip">🔥 {calculate_streak(df, today)} day streak</span>{chips}</div>""",
        unsafe_allow_html=True)
    cols = st.columns(len(cfg["routines"]))
    for col, (icon, title, tod, exercises) in zip(cols, cfg["routines"]):
        with col, st.container(border=True):
            _routine_column(profile, icon, title, tod, exercises, tod in done)
    st.subheader("📅 Calendar")
    months = 1
    if not df.empty:
        first = df["Date"].min()
        months = (today.year - first.year) * 12 + (today.month - first.month) + 1
    st.markdown(render_calendar_html(df, months_count=max(months, 1), today=today),
                unsafe_allow_html=True)


if __name__ == "__main__":
    main()
