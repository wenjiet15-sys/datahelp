"""Unit tests for the alternating single/double weekend schedule assistant."""

from __future__ import annotations

import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path

from src.android_bridge import generate_ics_content, write_android_artifacts
from src.notifier import build_tomorrow_message
from src.schedule_engine import ScheduleEngine

ROOT = Path(__file__).resolve().parent.parent


class TestScheduleEngine(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = ScheduleEngine.from_file(ROOT / "config.json")

    def test_alternating_saturdays_and_continuation_after_spring_festival(self) -> None:
        # 2027-01-02 is anchor single-rest Saturday -> work
        sat_single_1 = self.engine.get_day_status(dt.date(2027, 1, 2))
        self.assertTrue(sat_single_1.is_workday)
        self.assertEqual(sat_single_1.week_type, "单休周")
        self.assertEqual(sat_single_1.work_start, "08:00")
        self.assertEqual(sat_single_1.work_end, "17:15")

        # 2027-01-09 is double-rest Saturday -> rest
        sat_double_1 = self.engine.get_day_status(dt.date(2027, 1, 9))
        self.assertFalse(sat_double_1.is_workday)
        self.assertEqual(sat_double_1.week_type, "双休周")

        # 2027-01-16 -> single-rest Saturday (work)
        self.assertTrue(self.engine.get_day_status(dt.date(2027, 1, 16)).is_workday)
        # 2027-01-23 -> double-rest Saturday (rest)
        self.assertFalse(self.engine.get_day_status(dt.date(2027, 1, 23)).is_workday)
        # 2027-01-30 -> single-rest Saturday (work)
        self.assertTrue(self.engine.get_day_status(dt.date(2027, 1, 30)).is_workday)

        # Spring Festival holiday (2027-02-06 is double-rest Saturday & Spring Festival -> rest)
        self.assertFalse(self.engine.get_day_status(dt.date(2027, 2, 6)).is_workday)
        # Post-Spring-Festival continuation: 2027-02-13 is 6 weeks (42 days = 3*14) after 2027-01-02 -> single-rest Saturday (work)
        sat_after_sf = self.engine.get_day_status(dt.date(2027, 2, 13))
        self.assertTrue(sat_after_sf.is_workday)
        self.assertEqual(sat_after_sf.week_type, "单休周")

    def test_manual_overrides_jan_10_and_24(self) -> None:
        # 2027-01-10 and 2027-01-24 are configured as override workdays (调休上班)
        jan10 = self.engine.get_day_status(dt.date(2027, 1, 10))
        self.assertTrue(jan10.is_workday)
        self.assertEqual(jan10.category, "override_work")

        jan24 = self.engine.get_day_status(dt.date(2027, 1, 24))
        self.assertTrue(jan24.is_workday)
        self.assertEqual(jan24.category, "override_work")

    def test_holiday_overrides_weekday(self) -> None:
        # 2027-01-01 is Friday but New Year holiday -> rest
        ny = self.engine.get_day_status(dt.date(2027, 1, 1))
        self.assertFalse(ny.is_workday)
        self.assertEqual(ny.category, "holiday")
        self.assertIn("元旦", ny.reason)

    def test_build_tomorrow_message(self) -> None:
        title, content = build_tomorrow_message(self.engine, today=dt.date(2027, 1, 1))
        self.assertIn("明天上班", title)
        self.assertIn("08:00 - 17:15", content)
        self.assertIn("小周周六上班", content)

        title_rest, content_rest = build_tomorrow_message(self.engine, today=dt.date(2027, 1, 2))
        self.assertIn("明天休息", title_rest)
        self.assertIn("关闭", content_rest)

    def test_android_artifacts_and_ics(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = write_android_artifacts(self.engine, tmp, today=dt.date(2027, 1, 1), ics_days=14)
            self.assertEqual(paths["tomorrow_work_txt"].read_text(encoding="utf-8"), "1")

            status = json.loads(paths["status_json"].read_text(encoding="utf-8"))
            self.assertTrue(status["alarm"]["should_enable"])
            self.assertEqual(status["tomorrow"]["date"], "2027-01-02")

            ics = paths["schedule_ics"].read_text(encoding="utf-8")
            self.assertIn("BEGIN:VCALENDAR", ics)
            self.assertIn("END:VCALENDAR", ics)
            self.assertIn("DTSTART;VALUE=DATE:20270102", ics)

    def test_generate_ics_count(self) -> None:
        ics = generate_ics_content(self.engine, start_date=dt.date(2027, 1, 1), days=10)
        self.assertEqual(ics.count("BEGIN:VEVENT"), 10)


if __name__ == "__main__":
    unittest.main()
