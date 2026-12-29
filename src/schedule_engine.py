"""Core alternating single/double weekend (大小周) schedule calculation engine."""

from __future__ import annotations

import datetime as dt
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

try:
    import chinese_calendar  # type: ignore
except ImportError:
    chinese_calendar = None

WEEKDAY_CN = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]


@dataclass(frozen=True)
class DayStatus:
    """Represents the work/rest status for a specific date."""

    date: dt.date
    is_workday: bool
    category: str  # workday | single_rest_saturday | weekend_rest | holiday | override_work | override_rest
    reason: str
    week_type: str  # 单休周 | 双休周
    work_start: str | None
    work_end: str | None

    @property
    def weekday_cn(self) -> str:
        return WEEKDAY_CN[self.date.weekday()]

    def to_dict(self) -> dict[str, Any]:
        return {
            "date": self.date.isoformat(),
            "weekday": self.weekday_cn,
            "is_workday": self.is_workday,
            "status_text": "上班" if self.is_workday else "休息",
            "category": self.category,
            "reason": self.reason,
            "week_type": self.week_type,
            "work_start": self.work_start,
            "work_end": self.work_end,
        }


class ScheduleEngine:
    """Computes work/rest days under an alternating single/double weekend policy."""

    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config
        self.tz = ZoneInfo(config.get("timezone", "Asia/Shanghai"))
        work_hours = config.get("work_hours", {})
        self.work_start = work_hours.get("start", "08:00")
        self.work_end = work_hours.get("end", "17:15")
        alarm_cfg = config.get("alarm", {})
        self.alarm_time = alarm_cfg.get("work_alarm_time", "07:00")
        self.alarm_label = alarm_cfg.get("label", "上班闹钟")

        rotation = config.get("rotation", {})
        self.anchor_sat = dt.date.fromisoformat(
            rotation.get("anchor_single_rest_saturday", "2027-01-02")
        )
        if self.anchor_sat.weekday() != 5:
            raise ValueError(
                f"anchor_single_rest_saturday must be a Saturday, got {self.anchor_sat} "
                f"({WEEKDAY_CN[self.anchor_sat.weekday()]})"
            )
        self.cycle_days = int(rotation.get("cycle_days", 14))
        self.holidays: dict[str, str] = config.get("holidays", {})
        self.overrides: dict[str, dict[str, Any]] = config.get("overrides", {})

    @classmethod
    def from_file(cls, config_path: str | Path) -> "ScheduleEngine":
        path = Path(config_path)
        with path.open("r", encoding="utf-8") as f:
            config = json.load(f)
        return cls(config)

    def today(self) -> dt.date:
        return dt.datetime.now(self.tz).date()

    def is_single_rest_week(self, target_date: dt.date) -> bool:
        """Return True if target_date falls in a single-rest (Saturday working) week.

        Weeks run Monday through Sunday. The week containing anchor_sat is a
        single-rest week, and the pattern repeats every 14 days (post-holiday
        continuation follows the same fixed 14-day cycle).
        """
        saturday_of_week = target_date + dt.timedelta(days=(5 - target_date.weekday()))
        delta_days = (saturday_of_week - self.anchor_sat).days
        return (delta_days % self.cycle_days) == 0

    def _lookup_statutory_holiday(self, target_date: dt.date) -> tuple[bool | None, str | None]:
        """Check configured holidays first, then optional chinese_calendar."""
        iso = target_date.isoformat()
        if iso in self.holidays:
            return False, f"法定节假日（{self.holidays[iso]}）"

        if chinese_calendar is not None:
            try:
                on_holiday, holiday_name = chinese_calendar.get_holiday_detail(target_date)
                if on_holiday and holiday_name:
                    return False, f"法定节假日（{holiday_name}）"
            except NotImplementedError:
                pass
        return None, None

    def get_day_status(self, target_date: dt.date) -> DayStatus:
        """Compute the DayStatus for target_date with precedence:
        1. Manual overrides (調休 / 请假 / 临时排班)
        2. Statutory holidays
        3. Standard weekday / alternating weekend rule
        """
        iso = target_date.isoformat()
        single_rest = self.is_single_rest_week(target_date)
        week_type = "单休周" if single_rest else "双休周"

        # 1. Explicit manual override takes highest priority
        if iso in self.overrides:
            ov = self.overrides[iso]
            is_work = bool(ov.get("is_workday", True))
            reason = ov.get("reason") or ("调休上班" if is_work else "调休休息")
            return DayStatus(
                date=target_date,
                is_workday=is_work,
                category="override_work" if is_work else "override_rest",
                reason=reason,
                week_type=week_type,
                work_start=self.work_start if is_work else None,
                work_end=self.work_end if is_work else None,
            )

        # 2. Statutory holiday
        hol_work, hol_reason = self._lookup_statutory_holiday(target_date)
        if hol_work is False and hol_reason:
            return DayStatus(
                date=target_date,
                is_workday=False,
                category="holiday",
                reason=hol_reason,
                week_type=week_type,
                work_start=None,
                work_end=None,
            )

        # 3. Weekday / alternating weekend rule
        wd = target_date.weekday()
        if wd < 5:  # Mon - Fri
            return DayStatus(
                date=target_date,
                is_workday=True,
                category="workday",
                reason="正常工作日",
                week_type=week_type,
                work_start=self.work_start,
                work_end=self.work_end,
            )
        if wd == 5:  # Saturday
            if single_rest:
                return DayStatus(
                    date=target_date,
                    is_workday=True,
                    category="single_rest_saturday",
                    reason="小周周六上班",
                    week_type=week_type,
                    work_start=self.work_start,
                    work_end=self.work_end,
                )
            return DayStatus(
                date=target_date,
                is_workday=False,
                category="weekend_rest",
                reason="大周双休（周六）",
                week_type=week_type,
                work_start=None,
                work_end=None,
            )

        # Sunday
        return DayStatus(
            date=target_date,
            is_workday=False,
            category="weekend_rest",
            reason="周日休息",
            week_type=week_type,
            work_start=None,
            work_end=None,
        )

    def find_next_rest_day(self, start_date: dt.date, max_days: int = 30) -> tuple[DayStatus | None, int]:
        """Find the next rest day strictly after start_date."""
        for offset in range(1, max_days + 1):
            candidate = start_date + dt.timedelta(days=offset)
            status = self.get_day_status(candidate)
            if not status.is_workday:
                return status, offset
        return None, -1

    def find_next_double_rest(self, start_date: dt.date, max_days: int = 60) -> tuple[dt.date | None, int]:
        """Find the next consecutive >=2-day rest stretch starting on or after start_date."""
        for offset in range(0, max_days + 1):
            d1 = start_date + dt.timedelta(days=offset)
            d2 = d1 + dt.timedelta(days=1)
            if not self.get_day_status(d1).is_workday and not self.get_day_status(d2).is_workday:
                return d1, offset
        return None, -1

    def get_upcoming_days(self, start_date: dt.date, days: int = 7) -> list[DayStatus]:
        return [self.get_day_status(start_date + dt.timedelta(days=i)) for i in range(days)]
