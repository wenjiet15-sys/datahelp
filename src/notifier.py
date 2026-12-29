"""WeChat notification formatters and senders (PushPlus / ServerChan / WxPusher / WeCom)."""

from __future__ import annotations

import datetime as dt
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from .schedule_engine import DayStatus, ScheduleEngine


def build_tomorrow_message(engine: ScheduleEngine, today: dt.date | None = None) -> tuple[str, str]:
    """Build (title, markdown_content) for tomorrow's work/rest reminder."""
    base_today = today or engine.today()
    tomorrow = base_today + dt.timedelta(days=1)
    status = engine.get_day_status(tomorrow)

    if status.is_workday:
        title = f"⏰ 明天上班 | {tomorrow.month}月{tomorrow.day}日({status.weekday_cn}) {status.reason}"
        badge = "🟢 明天需要上班"
        alarm_tip = f"⏰ **闹钟提醒**：别忘了开启 **{engine.alarm_time}**（{engine.alarm_label}）"
        time_line = f"🕘 **工作时间**：{status.work_start} - {status.work_end}"
    else:
        title = f"🎉 明天休息 | {tomorrow.month}月{tomorrow.day}日({status.weekday_cn}) {status.reason}"
        badge = "🛌 明天休息，安心睡懒觉"
        alarm_tip = f"🔕 **闹钟提醒**：记得关闭 **{engine.alarm_time}**（{engine.alarm_label}）"
        time_line = "🕘 **工作时间**：无（休息日）"

    lines = [
        f"### {badge}",
        "",
        f"- **明天日期**：{tomorrow.isoformat()}（{status.weekday_cn}）",
        f"- **本周排班**：{status.week_type}",
        f"- **状态说明**：{status.reason}",
        f"- {time_line}",
        f"- {alarm_tip}",
    ]

    reminder_cfg = engine.config.get("reminder", {})
    if reminder_cfg.get("include_countdown", True):
        lines.append("")
        lines.append("#### 📅 休息倒计时")
        if status.is_workday:
            next_rest, rest_offset = engine.find_next_rest_day(tomorrow)
            if next_rest:
                lines.append(
                    f"- 距离下次休息还有 **{rest_offset}** 天（{next_rest.date.month}月{next_rest.date.day}日 {next_rest.weekday_cn} · {next_rest.reason}）"
                )
        next_double, double_offset = engine.find_next_double_rest(tomorrow)
        if next_double:
            if double_offset == 0:
                lines.append("- 🎊 明天就进入连休/双休啦！")
            else:
                lines.append(
                    f"- 距离下次双休/连休还有 **{double_offset}** 天（{next_double.month}月{next_double.day}日开始）"
                )

    if reminder_cfg.get("include_week_preview", True):
        lines.append("")
        lines.append("#### 🗓️ 未来 7 天排班一览")
        upcoming = engine.get_upcoming_days(tomorrow, days=7)
        for d in upcoming:
            icon = "💼" if d.is_workday else "🏖️"
            tag = "上班" if d.is_workday else "休息"
            lines.append(f"- {icon} {d.date.month:02d}-{d.date.day:02d} ({d.weekday_cn})：**{tag}**（{d.reason}）")

    return title, "\n".join(lines)


def _post_json(url: str, payload: dict[str, Any], timeout: int = 15) -> dict[str, Any]:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = resp.read().decode("utf-8", errors="replace")
        try:
            return json.loads(body)
        except json.JSONDecodeError:
            return {"raw": body}


def send_pushplus(token: str, title: str, content: str) -> dict[str, Any]:
    """Send WeChat message via PushPlus (http://www.pushplus.plus)."""
    payload = {
        "token": token,
        "title": title,
        "content": content,
        "template": "markdown",
    }
    return _post_json("http://www.pushplus.plus/send", payload)


def send_serverchan(sendkey: str, title: str, content: str) -> dict[str, Any]:
    """Send WeChat message via ServerChan Turbo (https://sct.ftqq.com)."""
    url = f"https://sctapi.ftqq.com/{sendkey}.send"
    data = urllib.parse.urlencode({"title": title, "desp": content}).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def send_wxpusher(app_token: str, uids: list[str], title: str, content: str) -> dict[str, Any]:
    """Send WeChat message via WxPusher (https://wxpusher.zjiecode.com)."""
    payload = {
        "appToken": app_token,
        "content": content,
        "summary": title,
        "contentType": 3,  # markdown
        "uids": uids,
    }
    return _post_json("https://wxpusher.zjiecode.com/api/send/message", payload)


def send_wecom_webhook(webhook_url: str, title: str, content: str) -> dict[str, Any]:
    """Send message via WeCom (企业微信) group bot webhook."""
    payload = {
        "msgtype": "markdown",
        "markdown": {
            "content": f"**{title}**\n\n{content}",
        },
    }
    return _post_json(webhook_url, payload)


def dispatch_notifications(title: str, content: str) -> list[dict[str, Any]]:
    """Send notifications through all configured channels from environment variables."""
    results: list[dict[str, Any]] = []

    pushplus_token = os.getenv("PUSHPLUS_TOKEN", "").strip()
    if pushplus_token:
        resp = send_pushplus(pushplus_token, title, content)
        results.append({"channel": "pushplus", "response": resp})

    serverchan_key = os.getenv("SERVERCHAN_KEY", "").strip()
    if serverchan_key:
        resp = send_serverchan(serverchan_key, title, content)
        results.append({"channel": "serverchan", "response": resp})

    wxpusher_token = os.getenv("WXPUSHER_APP_TOKEN", "").strip()
    wxpusher_uids = [u.strip() for u in os.getenv("WXPUSHER_UIDS", "").split(",") if u.strip()]
    if wxpusher_token and wxpusher_uids:
        resp = send_wxpusher(wxpusher_token, wxpusher_uids, title, content)
        results.append({"channel": "wxpusher", "response": resp})

    wecom_webhook = os.getenv("WECOM_WEBHOOK", "").strip()
    if wecom_webhook:
        resp = send_wecom_webhook(wecom_webhook, title, content)
        results.append({"channel": "wecom", "response": resp})

    return results
