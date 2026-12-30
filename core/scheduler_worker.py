# -*- coding: utf-8 -*-
"""core/scheduler_worker.py — седьмой слуга: сердце дома (Ф75).
Поток-планировщик умер в 01:52 при рестарте дома: жил в чужом
процессе. Теперь сердце живёт процессом, как уши: сердцебиение
в data/scheduler_status.json, жив = метка не старше 2 минут.
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.schedule import Scheduler

STATUS = ROOT / "data" / "scheduler_status.json"


def _write_status(state, jobs):
    tmp = STATUS.with_suffix(".tmp")
    payload = json.dumps(
        {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
         "state": state, "jobs": jobs},
        ensure_ascii=False)
    tmp.write_text(payload, encoding="utf-8")
    tmp.replace(STATUS)


def main():
    sched = Scheduler()
    while True:
        jobs = []
        try:
            for rec in sched.tick():
                jobs.append(rec["id"] if rec.get("ok") else rec["id"] + "!fail")
            _write_status("ok", jobs)
        except Exception as e:
            print("[scheduler] tick упал: %s" % e, flush=True)
            try:
                _write_status("fall", [str(e)[:120]])
            except Exception:
                pass
        time.sleep(30)


if __name__ == "__main__":
    sys.exit(main())
