#!/usr/bin/env python3
"""Self-running SEO autopilot: one process, no Task Scheduler required.

Start it once (double-click START_AUTOPILOT.bat or run the command below) and it
keeps the site growing by itself:

  * catches up immediately if the last successful run is older than 20 hours
  * runs the light daily cycle at the time in config.json -> daily_schedule
    (11:00 by default)
  * runs the full weekly cycle (3-4 articles, 6 refreshes, backlinks) on Monday
  * writes every run to automation/logs/autopilot.log and a heartbeat to
    automation/data/autopilot.json so you can see it is alive
  * holds a lock so a scheduled-task run and the autopilot never collide
  * survives a failed run: the error is logged and the next slot still runs

Commands:
  python automation/autopilot.py              # run forever
  python automation/autopilot.py --once       # one auto cycle, then exit
  python automation/autopilot.py --weekly     # one full weekly cycle, then exit
  python automation/autopilot.py --interval-minutes 5   # testing cadence
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import seo_common as C  # noqa: E402

LOG = C.LOGS / "autopilot.log"
HEART = C.DATA / "autopilot.json"
LOCK = C.DATA / "pipeline.lock"
STALE_HOURS = 20


def log(msg: str) -> None:
    C.ensure_dirs()
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {msg}"
    print(line, flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def acquire_lock() -> bool:
    """Exclusive create; a lock older than 6h is considered stale."""
    C.ensure_dirs()
    try:
        if LOCK.exists() and time.time() - LOCK.stat().st_mtime > 6 * 3600:
            LOCK.unlink()
        fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        return False
    with os.fdopen(fd, "w") as f:
        f.write(str(os.getpid()))
    return True


def release_lock() -> None:
    try:
        LOCK.unlink()
    except FileNotFoundError:
        pass


def last_success() -> dt.datetime | None:
    st = C.load_json(C.DATA / "state.json", {})
    raw = st.get("last_success") or st.get("last_run")
    try:
        return dt.datetime.fromisoformat(raw) if raw else None
    except ValueError:
        return None


def run_cycle(mode: str, extra: list[str] | None = None) -> int:
    cmd = [sys.executable, "-I", str(HERE / "weekly_pipeline.py"), "--mode", mode]
    if extra:
        cmd += extra
    log(f"starting {mode} cycle: {' '.join(cmd[1:])}")
    C.save_json(HEART, {"alive": True, "pid": os.getpid(),
                        "cycle_started": dt.datetime.now().isoformat(timespec="seconds")})
    if not acquire_lock():
        log("another run is active (pipeline.lock) - skipping this slot")
        return 0
    started = time.time()
    env = os.environ.copy()
    env["HARMONY_LOCKED"] = "1"   # pipeline must not refuse the lock we hold
    try:
        proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True,
                              encoding="utf-8", errors="ignore", timeout=3 * 3600,
                              env=env)
        out = (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")
        with LOG.open("a", encoding="utf-8") as f:
            f.write(out.rstrip() + "\n")
        ok = proc.returncode == 0
        log(f"{mode} cycle finished rc={proc.returncode} in {int(time.time() - started)}s")
        C.save_json(HEART, {
            "alive": True,
            "pid": os.getpid(),
            "last_cycle": dt.datetime.now().isoformat(timespec="seconds"),
            "last_mode": mode,
            "last_ok": ok,
            "last_rc": proc.returncode,
            "duration_s": int(time.time() - started),
        })
        return proc.returncode
    except subprocess.TimeoutExpired:
        log("cycle exceeded 3h - killed")
        return 1
    except Exception as e:  # noqa: BLE001
        log(f"cycle crashed: {e}")
        return 1
    finally:
        release_lock()


def next_run_at(now: dt.datetime, schedule: str, weekly_monday: bool) -> dt.datetime:
    """Next scheduled slot after *now*."""
    try:
        hh, mm = [int(x) for x in schedule.split(":")[:2]]
    except ValueError:
        hh, mm = 11, 0
    target = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if target <= now:
        target += dt.timedelta(days=1)
    if weekly_monday and target.weekday() != 0:
        target += dt.timedelta(days=(7 - target.weekday()) % 7)
    return target


def already_running() -> bool:
    """True when a live autopilot wrote its heartbeat in the last 15 minutes."""
    try:
        age = time.time() - HEART.stat().st_mtime
        beat = C.load_json(HEART, {})
        return age < 900 and bool(beat.get("alive"))
    except OSError:
        return False


def loop(interval_minutes: int | None) -> int:
    C.ensure_dirs()
    if already_running():
        log("another autopilot is already running - this instance exits")
        return 0
    schedule = str(C.CFG.get("daily_schedule", "11:00"))
    log(f"autopilot started · daily at {schedule} · weekly on Monday · pid {os.getpid()}")

    # Catch up if the site has not been updated recently.
    last = last_success()
    if last is None or (dt.datetime.now() - last).total_seconds() > STALE_HOURS * 3600:
        log("last successful run is stale - catching up now")
        run_cycle("auto")

    while True:
        try:
            now = dt.datetime.now()
            if interval_minutes:
                nxt = now + dt.timedelta(minutes=interval_minutes)
            else:
                nxt = next_run_at(now, schedule, weekly_monday=False)
            wait = max(5, (nxt - now).total_seconds())
            log(f"next run at {nxt:%Y-%m-%d %H:%M} (sleeping {int(wait)}s)")
            C.save_json(HEART, {"alive": True, "pid": os.getpid(),
                                "next_run": nxt.isoformat(timespec="seconds")})
            # Sleep in short chunks so the heartbeat stays fresh and Ctrl+C works.
            end = time.time() + wait
            last_beat = time.time()
            while time.time() < end:
                time.sleep(min(60, max(1, end - time.time())))
                if time.time() - last_beat > 600:
                    last_beat = time.time()
                    C.save_json(HEART, {"alive": True, "pid": os.getpid(),
                                        "next_run": nxt.isoformat(timespec="seconds")})
            mode = "weekly" if dt.datetime.now().weekday() == 0 else "daily"
            run_cycle(mode, ["--ai"])
        except KeyboardInterrupt:
            log("autopilot stopped by user")
            C.save_json(HEART, {"alive": False, "pid": os.getpid(),
                                "stopped": dt.datetime.now().isoformat(timespec="seconds")})
            break
        except Exception as e:  # noqa: BLE001
            log(f"loop error: {e}; retrying in 15 minutes")
            time.sleep(900)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true", help="one auto cycle, then exit")
    ap.add_argument("--weekly", action="store_true", help="one weekly cycle, then exit")
    ap.add_argument("--interval-minutes", type=int, default=None,
                    help="testing: run every N minutes instead of the daily slot")
    args = ap.parse_args()
    if args.once:
        return run_cycle("auto")
    if args.weekly:
        return run_cycle("weekly")
    return loop(args.interval_minutes)


if __name__ == "__main__":
    raise SystemExit(main())
