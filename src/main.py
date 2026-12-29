"""CLI entrypoint for the alternating single/double weekend date assistant."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

from .android_bridge import write_android_artifacts
from .notifier import build_tomorrow_message, dispatch_notifications
from .schedule_engine import ScheduleEngine


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="大小周排班提醒与安卓闹钟助手")
    parser.add_argument(
        "--config",
        default="config.json",
        help="排班配置文件路径（默认：config.json）",
    )
    parser.add_argument(
        "--date",
        default=None,
        help="模拟“今天”的日期，格式 YYYY-MM-DD（默认使用当前北京时间）",
    )
    parser.add_argument(
        "--docs-dir",
        default="docs",
        help="输出 status.json / tomorrow_work.txt / schedule.ics 的目录（默认：docs）",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="仅预览消息并生成静态文件，不发送微信通知",
    )
    parser.add_argument(
        "--skip-artifacts",
        action="store_true",
        help="跳过生成 docs/ 下的状态文件与日历文件",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    engine = ScheduleEngine.from_file(Path(args.config))
    today = dt.date.fromisoformat(args.date) if args.date else engine.today()

    title, content = build_tomorrow_message(engine, today=today)
    print(f"=== 提醒标题 ===\n{title}\n")
    print(f"=== 提醒内容 ===\n{content}\n")

    if not args.skip_artifacts:
        files = write_android_artifacts(engine, args.docs_dir, today=today)
        print("=== 已更新静态接口与日历文件 ===")
        for key, path in files.items():
            print(f"- {key}: {path}")
        print()

    if args.dry_run:
        print("[dry-run] 已跳过微信推送。")
        return 0

    results = dispatch_notifications(title, content)
    if not results:
        print(
            "[提示] 未检测到微信推送环境变量（PUSHPLUS_TOKEN / SERVERCHAN_KEY / "
            "WXPUSHER_APP_TOKEN / WECOM_WEBHOOK），本次未发送推送。"
        )
        return 0

    print("=== 推送结果 ===")
    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
