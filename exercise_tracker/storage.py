from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo
from io import StringIO
from pathlib import Path
import base64
import json
import urllib.error
import urllib.request
import pandas as pd
import streamlit as st

COLUMNS = ["Date", "TimeOfDay", "Exercise"]
LOCAL_CSV = Path(__file__).resolve().parent / "data" / "exercise.csv"


def _github_config() -> dict[str, str] | None:
    cfg = st.secrets.get("github", {})
    token = cfg.get("token", "")
    repo = cfg.get("repo", "")
    if not (token and repo):
        return None
    return {
        "token": token,
        "repo": repo,
        "path": cfg.get("path", "exercise_tracker/data/exercise.csv"),
        "branch": cfg.get("branch", "main"),
    }


def is_github_enabled() -> bool:
    return _github_config() is not None


def _gh_api(method: str, url: str, token: str, payload: dict | None = None) -> dict:
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "exercise-tracker",
    }
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=15) as res:
        return json.loads(res.read().decode("utf-8"))


def _normalize(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=COLUMNS)
    out = df.copy()
    out["Date"] = pd.to_datetime(out["Date"]).dt.date
    out["TimeOfDay"] = out.get("TimeOfDay", "Morning").fillna("Morning")
    return out[COLUMNS]


def load_logs(filename: str = "exercise.csv") -> tuple[pd.DataFrame, str | None]:
    cfg = _github_config()
    if cfg:
        cfg = {**cfg, "path": cfg["path"].rsplit("/", 1)[0] + "/" + filename}
    if cfg:
        url = f"https://api.github.com/repos/{cfg['repo']}/contents/{cfg['path']}?ref={cfg['branch']}"
        try:
            res = _gh_api("GET", url, cfg["token"])
        except urllib.error.HTTPError as e:
            if e.code == 404:
                # ファイル未作成か、repo/branch指定を確認
                return pd.DataFrame(columns=COLUMNS), None
            st.error(f"GitHub API GET failed (HTTP {e.code}). Check token permissions, repo, and branch.")
            return pd.DataFrame(columns=COLUMNS), None
        raw = base64.b64decode(res.get("content", "").replace("\n", "")).decode("utf-8")
        return _normalize(pd.read_csv(StringIO(raw))), res.get("sha")
    local = LOCAL_CSV.parent / filename
    if local.exists():
        return _normalize(pd.read_csv(local)), None
    return pd.DataFrame(columns=COLUMNS), None

def save_logs(df: pd.DataFrame, sha: str | None, filename: str = "exercise.csv") -> None:
    out = _normalize(df)
    out_for_csv = out.assign(Date=out["Date"].astype(str))
    csv_text = out_for_csv.to_csv(index=False, encoding="utf-8")

    cfg = _github_config()
    if cfg:
        cfg = {**cfg, "path": cfg["path"].rsplit("/", 1)[0] + "/" + filename}
        url = f"https://api.github.com/repos/{cfg['repo']}/contents/{cfg['path']}"
        payload = {
            "message": f"Update exercise log ({datetime.now(ZoneInfo("Asia/Singapore")).date().isoformat()})",
            "content": base64.b64encode(csv_text.encode("utf-8")).decode("ascii"),
            "branch": cfg["branch"],
        }
        # Always fetch the current sha right before writing; retry on 409
        # (sha conflict) with a fresh sha.
        for attempt in range(3):
            try:
                payload["sha"] = _gh_api(
                    "GET", url + f"?ref={cfg['branch']}", cfg["token"]).get("sha")
            except urllib.error.HTTPError:
                payload.pop("sha", None)
            try:
                _gh_api("PUT", url, cfg["token"], payload=payload)
                return
            except urllib.error.HTTPError as e:
                if e.code == 409 and attempt < 2:
                    continue
                st.error(f"GitHub save failed (HTTP {e.code}) for {cfg['path']}.")
                raise

    local = LOCAL_CSV.parent / filename
    local.parent.mkdir(parents=True, exist_ok=True)
    local.write_text(csv_text, encoding="utf-8")
