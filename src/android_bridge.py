"""Generate Android alarm automation endpoints (JSON/TXT) and iCalendar (.ics) feed."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

from .schedule_engine import ScheduleEngine


def generate_status_payload(
    engine: ScheduleEngine,
    today: dt.date | None = None,
    preview_days: int = 60,
) -> dict[str, Any]:
    base_today = today or engine.today()
    tomorrow = base_today + dt.timedelta(days=1)
    today_status = engine.get_day_status(base_today)
    tomorrow_status = engine.get_day_status(tomorrow)
    next_rest, rest_offset = engine.find_next_rest_day(tomorrow)
    next_double, double_offset = engine.find_next_double_rest(tomorrow)

    upcoming = [d.to_dict() for d in engine.get_upcoming_days(base_today, days=preview_days)]

    return {
        "updated_at": dt.datetime.now(engine.tz).isoformat(timespec="seconds"),
        "today": today_status.to_dict(),
        "tomorrow": tomorrow_status.to_dict(),
        "alarm": {
            "should_enable": tomorrow_status.is_workday,
            "time": engine.alarm_time,
            "label": engine.alarm_label,
        },
        "countdown": {
            "next_rest_date": next_rest.date.isoformat() if next_rest else None,
            "next_rest_days": rest_offset if next_rest else None,
            "next_double_rest_date": next_double.isoformat() if next_double else None,
            "next_double_rest_days": double_offset if next_double else None,
        },
        "upcoming": upcoming,
    }


def generate_ics_content(
    engine: ScheduleEngine,
    start_date: dt.date | None = None,
    days: int = 180,
) -> str:
    """Generate an RFC 5545 iCalendar (.ics) file for phone calendar subscription."""
    base_start = start_date or engine.today()
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//DataHelp//Work Schedule Assistant//ZH",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:大小周排班助手",
        f"X-WR-TIMEZONE:{engine.config.get('timezone', 'Asia/Shanghai')}",
    ]

    for offset in range(days):
        cur = base_start + dt.timedelta(days=offset)
        st = engine.get_day_status(cur)
        dt_start = cur.strftime("%Y%m%d")
        dt_end = (cur + dt.timedelta(days=1)).strftime("%Y%m%d")
        uid = f"datahelp-{dt_start}@wenjiet15-sys"

        if st.is_workday:
            summary = f"上班 ({st.work_start}-{st.work_end}) · {st.reason}"
        else:
            summary = f"休息 · {st.reason}"

        description = (
            f"本周类型：{st.week_type}\\n"
            f"状态：{st.reason}\\n"
            f"闹钟：{'开启 ' + engine.alarm_time if st.is_workday else '无需闹钟'}"
        )

        lines.extend(
            [
                "BEGIN:VEVENT",
                f"UID:{uid}",
                f"DTSTAMP:{stamp}",
                f"DTSTART;VALUE=DATE:{dt_start}",
                f"DTEND;VALUE=DATE:{dt_end}",
                f"SUMMARY:{summary}",
                f"DESCRIPTION:{description}",
                "END:VEVENT",
            ]
        )

    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


def write_android_artifacts(
    engine: ScheduleEngine,
    output_dir: str | Path,
    today: dt.date | None = None,
    ics_days: int = 180,
) -> dict[str, Path]:
    """Write status.json, tomorrow_work.txt, and schedule.ics into output_dir."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    payload = generate_status_payload(engine, today=today)
    status_path = out / "status.json"
    status_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Ultra-simple plain-text endpoint for Android MacroDroid / Tasker ("1" = work, "0" = rest)
    flag_path = out / "tomorrow_work.txt"
    flag_value = "1" if payload["alarm"]["should_enable"] else "0"
    flag_path.write_text(flag_value, encoding="utf-8")

    ics_path = out / "schedule.ics"
    ics_content = generate_ics_content(engine, start_date=today, days=ics_days)
    ics_path.write_text(ics_content, encoding="utf-8")

    return {
        "status_json": status_path,
        "tomorrow_work_txt": flag_path,
        "schedule_ics": ics_path,
    }
