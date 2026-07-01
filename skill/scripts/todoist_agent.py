"""Todoist CLI for agent-driven task workflows.

The agent should parse natural language into explicit fields before calling
this CLI. This keeps date handling predictable and avoids leaking API tokens.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import date, datetime, time as datetime_time, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable
from zoneinfo import ZoneInfo

import requests


API_BASE_URL = "https://api.todoist.com/api/v1"
TOKEN_ENV_VAR = "TODOIST_API_TOKEN"
DEFAULT_PROJECTS = ("工作", "学习", "生活", "等待中")
DEFAULT_TIMEZONE = "Asia/Shanghai"

AUTO_PROJECT_KEYWORDS: dict[str, tuple[str, ...]] = {
    "等待中": ("等", "等待", "跟进", "回复", "反馈"),
    "学习": ("AI", "LangChain", "文档", "学习", "课程", "论文", "教程"),
    "工作": ("会议", "方案", "客户", "项目", "报表", "数据分析"),
    "生活": ("买", "缴费", "体检", "家里", "生活", "下单", "电瓶车"),
}

AUTO_LABEL_KEYWORDS: dict[str, tuple[str, ...]] = {
    "AI": ("AI", "大模型", "Agent", "LangChain", "OpenAI"),
    "LangChain": ("LangChain",),
    "文档": ("文档", "资料", "教程"),
    "微信生态": ("微信", "公众号", "小程序", "视频号"),
    "复盘": ("复盘", "总结"),
    "跟进": ("等", "等待", "跟进", "回复", "反馈"),
}

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")


class TodoistConfigError(RuntimeError):
    """Raised when local Todoist configuration is incomplete."""


class TodoistAPIError(RuntimeError):
    """Raised when Todoist rejects an API request."""


def print_json(data: Any) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def get_token() -> str:
    token = os.getenv(TOKEN_ENV_VAR) or os.environ.get(TOKEN_ENV_VAR)
    if token:
        return token
    raise TodoistConfigError(
        f"Missing {TOKEN_ENV_VAR}. Configure it in PowerShell with: "
        f'setx {TOKEN_ENV_VAR} "your_todoist_api_token"'
    )


def api_request(
    method: str,
    path: str,
    token: str,
    payload: dict[str, Any] | None = None,
    params: dict[str, Any] | None = None,
) -> Any:
    last_error: requests.RequestException | None = None
    for attempt in range(3):
        try:
            response = requests.request(
                method,
                f"{API_BASE_URL}{path}",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
                json=payload,
                params=params,
                timeout=20,
            )
            break
        except requests.RequestException as exc:
            last_error = exc
            if attempt == 2:
                raise
            time.sleep(1 + attempt)
    else:
        raise last_error or RuntimeError("Todoist request failed")

    if response.status_code >= 400:
        raise TodoistAPIError(
            f"Todoist API request failed: HTTP {response.status_code} {response.text}"
        )

    if not response.text:
        return None

    return response.json()


def paginated_get(
    path: str, token: str, params: dict[str, Any] | None = None
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    cursor: str | None = None

    while True:
        request_params = dict(params or {})
        if cursor:
            request_params["cursor"] = cursor
        response = api_request("GET", path, token, params=request_params or None)
        if isinstance(response, dict) and "results" in response:
            results.extend(response.get("results") or [])
            cursor = response.get("next_cursor")
            if cursor:
                continue
            return results
        if isinstance(response, list):
            return response
        return []


def require_content(content: str) -> str:
    value = content.strip()
    if not value:
        raise ValueError("content is required and cannot be empty")
    return value


def normalize_priority(priority: int | None) -> int | None:
    if priority is None:
        return None
    if priority < 1 or priority > 4:
        raise ValueError("priority must be between 1 and 4")
    return priority


def split_values(values: list[str] | None) -> list[str]:
    if not values:
        return []
    result: list[str] = []
    for value in values:
        for part in value.split(","):
            item = part.strip()
            if item:
                result.append(item)
    return result


def unique_preserve_order(values: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        if value not in seen:
            seen.add(value)
            result.append(value)
    return result


def infer_labels(content: str) -> list[str]:
    lowered = content.lower()
    labels: list[str] = []
    for label, keywords in AUTO_LABEL_KEYWORDS.items():
        if any(keyword.lower() in lowered for keyword in keywords):
            labels.append(label)
    return labels


def collect_labels(args: argparse.Namespace) -> list[str]:
    content = getattr(args, "content", "") or ""
    labels = split_values(getattr(args, "labels", None))
    keywords = split_values(getattr(args, "keywords", None))
    if getattr(args, "auto_labels", False) and content:
        labels.extend(infer_labels(content))
    labels.extend(keywords)
    return unique_preserve_order(labels)


def build_description(args: argparse.Namespace) -> str | None:
    description = getattr(args, "description", None)
    keywords = split_values(getattr(args, "keywords", None))
    if not keywords:
        return description
    keyword_line = f"关键词：{'、'.join(keywords)}"
    if description:
        if "关键词：" in description:
            return description
        return f"{description}\n{keyword_line}"
    return keyword_line


def build_task_payload(args: argparse.Namespace, require_any: bool = True) -> dict[str, Any]:
    payload: dict[str, Any] = {}

    if getattr(args, "content", None) is not None:
        payload["content"] = require_content(args.content)
    description = build_description(args)
    if description is not None:
        payload["description"] = description
    if getattr(args, "due_date", None):
        payload["due_date"] = args.due_date
    if getattr(args, "due_datetime", None):
        payload["due_datetime"] = args.due_datetime
    if getattr(args, "priority", None) is not None:
        payload["priority"] = normalize_priority(args.priority)
    if getattr(args, "project_id", None):
        payload["project_id"] = args.project_id
    labels = collect_labels(args)
    if labels:
        payload["labels"] = labels

    if require_any and not payload:
        raise ValueError("at least one task field is required")
    return payload


def summarize_task(task: dict[str, Any]) -> dict[str, Any]:
    due = task.get("due") or {}
    return {
        "id": task.get("id"),
        "content": task.get("content"),
        "description": task.get("description") or "",
        "labels": task.get("labels") or [],
        "due": due.get("string") or due.get("date"),
        "due_date": due.get("date"),
        "timezone": due.get("timezone"),
        "priority": task.get("priority"),
        "project_id": task.get("project_id"),
    }


def list_projects(token: str) -> list[dict[str, Any]]:
    return paginated_get("/projects", token)


def find_project_by_name(projects: Iterable[dict[str, Any]], name: str) -> dict[str, Any] | None:
    return next((project for project in projects if project.get("name") == name), None)


def ensure_projects(token: str, names: Iterable[str] = DEFAULT_PROJECTS) -> dict[str, Any]:
    projects = list_projects(token)
    existing = {project.get("name"): project for project in projects}
    ensured: list[dict[str, Any]] = []

    for name in names:
        project = existing.get(name)
        created = False
        if not project:
            try:
                project = api_request("POST", "/projects", token, {"name": name})
                created = True
            except TodoistAPIError as exc:
                ensured.append(
                    {
                        "name": name,
                        "id": None,
                        "created": False,
                        "available": False,
                        "error": str(exc),
                    }
                )
                continue
        ensured.append(
            {
                "name": project.get("name"),
                "id": project.get("id"),
                "created": created,
                "available": True,
            }
        )

    return {"projects": ensured}


def classify_project_name(content: str) -> str | None:
    for project_name, keywords in AUTO_PROJECT_KEYWORDS.items():
        if any(keyword.lower() in content.lower() for keyword in keywords):
            return project_name
    return None


def resolve_project_id(token: str, project: str | None) -> str | None:
    if not project:
        return None

    projects = list_projects(token)
    match = find_project_by_name(projects, project)
    if match:
        return str(match["id"])

    if any(str(item.get("id")) == project for item in projects):
        return project

    raise ValueError(f"project not found: {project}")


def resolve_auto_project_id(token: str, content: str) -> tuple[str | None, str | None]:
    project_name = classify_project_name(content)
    if not project_name:
        return None, None

    ensure_projects(token)
    try:
        project_id = resolve_project_id(token, project_name)
    except ValueError:
        return project_name, None
    return project_name, project_id


def parse_due_local_date(task: dict[str, Any], tz: ZoneInfo) -> date | None:
    due = task.get("due")
    if not due:
        return None

    due_date = due.get("date")
    if not due_date:
        return None

    if "T" not in due_date:
        return date.fromisoformat(due_date)

    normalized = due_date.replace("Z", "+00:00")
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=ZoneInfo(due.get("timezone") or DEFAULT_TIMEZONE))
    return parsed.astimezone(tz).date()


def filter_tasks_by_scope(
    tasks: Iterable[dict[str, Any]], scope: str, today: date, tz: ZoneInfo
) -> list[dict[str, Any]]:
    filtered: list[dict[str, Any]] = []

    for task in tasks:
        due_date = parse_due_local_date(task, tz)

        if scope == "all":
            include = True
        elif scope == "today":
            include = due_date == today
        elif scope == "today-overdue":
            include = due_date is not None and due_date <= today
        elif scope == "week":
            include = due_date is not None and 0 <= (due_date - today).days <= 6
        else:
            raise ValueError(f"unsupported scope: {scope}")

        if include:
            summary = summarize_task(task)
            summary["local_due_date"] = due_date.isoformat() if due_date else None
            summary["is_overdue"] = due_date is not None and due_date < today
            filtered.append(summary)

    return filtered


def command_ensure_projects(args: argparse.Namespace) -> int:
    token = get_token()
    print_json(ensure_projects(token))
    return 0


def command_create(args: argparse.Namespace) -> int:
    token = None if args.dry_run else get_token()
    payload = build_task_payload(args)

    project_name: str | None = None
    if args.project:
        if args.dry_run:
            payload["project"] = args.project
        else:
            payload["project_id"] = resolve_project_id(token or "", args.project)
    elif args.auto_project:
        if args.dry_run:
            project_name = classify_project_name(payload["content"])
            if project_name:
                payload["project"] = project_name
        else:
            project_name, project_id = resolve_auto_project_id(token or "", payload["content"])
            if project_id:
                payload["project_id"] = project_id
            elif project_name == "等待中":
                payload["labels"] = unique_preserve_order((payload.get("labels") or []) + ["等待中"])

    if args.dry_run:
        print_json({"dry_run": True, "payload": payload})
        return 0

    task = api_request("POST", "/tasks", token or "", payload)
    summary = summarize_task(task)
    if project_name:
        summary["auto_project"] = project_name
        if "project_id" not in payload:
            summary["auto_project_status"] = "project_unavailable_fallback_inbox"
    print_json(summary)
    return 0


def command_quick_add(args: argparse.Namespace) -> int:
    payload: dict[str, Any] = {"text": require_content(args.text)}
    if args.note:
        payload["note"] = args.note
    if args.reminder:
        payload["reminder"] = args.reminder
    if args.auto_reminder:
        payload["auto_reminder"] = True
    if args.meta:
        payload["meta"] = True

    if args.dry_run:
        print_json({"dry_run": True, "payload": payload})
        return 0

    token = get_token()
    result = api_request("POST", "/tasks/quick", token, payload)
    print_json(result or {"created": True, "text": args.text})
    return 0

def command_list(args: argparse.Namespace) -> int:
    token = get_token()
    tz = ZoneInfo(args.timezone)
    today = date.fromisoformat(args.today) if args.today else datetime.now(tz).date()
    tasks = paginated_get("/tasks", token)
    filtered = filter_tasks_by_scope(tasks, args.scope, today, tz)
    print_json({"scope": args.scope, "today": today.isoformat(), "tasks": filtered})
    return 0


def get_today(args: argparse.Namespace) -> date:
    tz = ZoneInfo(getattr(args, "timezone", DEFAULT_TIMEZONE))
    return date.fromisoformat(args.today) if getattr(args, "today", None) else datetime.now(tz).date()


def task_sort_key(task: dict[str, Any]) -> tuple[int, str, int]:
    due = task.get("due") or ""
    return (0 if task.get("is_overdue") else 1, due, -(task.get("priority") or 1))


def build_day_plan(tasks: list[dict[str, Any]], today: date) -> str:
    overdue = [task for task in tasks if task.get("is_overdue")]
    today_tasks = [task for task in tasks if not task.get("is_overdue")]
    ordered = sorted(tasks, key=task_sort_key)
    lines = [
        f"# 今日计划 {today.isoformat()}",
        "",
        f"- 今天任务：{len(today_tasks)} 个",
        f"- 逾期任务：{len(overdue)} 个",
        "",
        "## 建议顺序",
    ]
    if not ordered:
        lines.append("- 暂无今天或逾期待办。")
    for index, task in enumerate(ordered, 1):
        due = task.get("due") or "无时间"
        overdue_mark = "（逾期）" if task.get("is_overdue") else ""
        labels = f" [{'、'.join(task.get('labels') or [])}]" if task.get("labels") else ""
        lines.append(f"{index}. {due} {task.get('content')}{labels} {overdue_mark}".rstrip())
    lines.extend(["", "## 建议", "- 优先处理逾期任务；超过 60 分钟的任务先拆成 30 分钟动作。"])
    return "\n".join(lines)


def command_plan_day(args: argparse.Namespace) -> int:
    token = get_token()
    today = get_today(args)
    tz = ZoneInfo(args.timezone)
    tasks = paginated_get("/tasks", token)
    filtered = filter_tasks_by_scope(tasks, "today-overdue", today, tz)
    markdown = build_day_plan(filtered, today)
    result: dict[str, Any] = {"today": today.isoformat(), "markdown": markdown, "tasks": filtered}
    if args.output:
        path = Path(args.output)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(markdown, encoding="utf-8")
        result["output"] = str(path)
    print_json(result)
    return 0


def completed_range(today: date, tz: ZoneInfo) -> tuple[str, str]:
    start = datetime.combine(today, datetime_time.min, tzinfo=tz).astimezone(timezone.utc)
    end = datetime.combine(today + timedelta(days=1), datetime_time.min, tzinfo=tz).astimezone(timezone.utc)
    return start.isoformat().replace("+00:00", "Z"), end.isoformat().replace("+00:00", "Z")


def list_completed_today(token: str, today: date, tz: ZoneInfo) -> tuple[list[dict[str, Any]], str | None]:
    since, until = completed_range(today, tz)
    try:
        tasks = paginated_get(
            "/tasks/completed/by_completion_date",
            token,
            params={"since": since, "until": until, "limit": 100},
        )
        return tasks, None
    except (TodoistAPIError, requests.RequestException) as exc:
        return [], str(exc)


def build_day_review(
    pending: list[dict[str, Any]], completed: list[dict[str, Any]], today: date, completed_error: str | None
) -> str:
    overdue = [task for task in pending if task.get("is_overdue")]
    today_pending = [task for task in pending if not task.get("is_overdue")]
    lines = [
        f"# 每日复盘 {today.isoformat()}",
        "",
        f"- 已完成：{len(completed)} 个",
        f"- 今天未完成：{len(today_pending)} 个",
        f"- 逾期未完成：{len(overdue)} 个",
    ]
    if completed_error:
        lines.append(f"- 已完成任务读取失败：{completed_error}")
    lines.extend(["", "## 已完成"])
    if completed:
        for task in completed:
            lines.append(f"- {task.get('content') or task.get('task_content') or task.get('id')}")
    else:
        lines.append("- 暂无可读取的已完成任务。")
    lines.extend(["", "## 未完成"])
    if pending:
        for task in sorted(pending, key=task_sort_key):
            mark = "（逾期）" if task.get("is_overdue") else ""
            lines.append(f"- {task.get('due') or '无时间'} {task.get('content')} {mark}".rstrip())
    else:
        lines.append("- 今天没有未完成或逾期任务。")
    lines.extend(["", "## 明日建议", "- 把未完成任务拆到具体时间段；等待中任务单独设置跟进日期。"])
    return "\n".join(lines)


def command_review_day(args: argparse.Namespace) -> int:
    token = get_token()
    today = get_today(args)
    tz = ZoneInfo(args.timezone)
    tasks = paginated_get("/tasks", token)
    pending = filter_tasks_by_scope(tasks, "today-overdue", today, tz)
    completed, completed_error = list_completed_today(token, today, tz)
    markdown = build_day_review(pending, completed, today, completed_error)
    result: dict[str, Any] = {
        "today": today.isoformat(),
        "markdown": markdown,
        "pending": pending,
        "completed": completed,
        "completed_error": completed_error,
    }
    if args.output:
        path = Path(args.output)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(markdown, encoding="utf-8")
        result["output"] = str(path)
    print_json(result)
    return 0


def extract_action_lines(text: str) -> list[str]:
    actions: list[str] = []
    for raw_line in text.splitlines():
        line = raw_line.strip().lstrip("-*0123456789.、) ")
        if not line:
            continue
        if any(marker in line for marker in ("要做", "待办", "提醒", "跟进", "整理", "看完", "下单", "联系", "复盘")):
            actions.append(line)
    return unique_preserve_order(actions)


def command_extract_actions(args: argparse.Namespace) -> int:
    text = args.text
    if args.file:
        text = Path(args.file).read_text(encoding="utf-8")
    if not text:
        raise ValueError("provide --text or --file")
    actions = []
    for line in extract_action_lines(text):
        item = argparse.Namespace(
            content=line,
            description=None,
            due_date=None,
            due_datetime=None,
            priority=None,
            project_id=None,
            labels=None,
            keywords=None,
            auto_labels=True,
        )
        actions.append(build_task_payload(item))
    print_json({"dry_run": True, "actions": actions})
    return 0


def command_update(args: argparse.Namespace) -> int:
    token = None if args.dry_run else get_token()
    payload = build_task_payload(args, require_any=False)

    if args.project:
        if args.dry_run:
            payload["project"] = args.project
        else:
            payload["project_id"] = resolve_project_id(token or "", args.project)

    if not payload:
        raise ValueError("at least one task field is required")

    if args.dry_run:
        print_json({"dry_run": True, "id": args.id, "payload": payload})
        return 0

    task = api_request("POST", f"/tasks/{args.id}", token or "", payload)
    print_json(summarize_task(task))
    return 0


def command_delete(args: argparse.Namespace) -> int:
    token = get_token()
    api_request("DELETE", f"/tasks/{args.id}", token)
    print_json({"id": args.id, "deleted": True})
    return 0


def add_task_fields(parser: argparse.ArgumentParser, content_required: bool) -> None:
    parser.add_argument("--content", required=content_required, help="Task content.")
    parser.add_argument("--description", help="Task description.")
    parser.add_argument("--due-date", help="Due date, e.g. 2026-07-03.")
    parser.add_argument(
        "--due-datetime",
        help="ISO 8601 due datetime, e.g. 2026-07-01T15:00:00+08:00.",
    )
    parser.add_argument("--priority", type=int, choices=[1, 2, 3, 4])
    parser.add_argument("--project", help="Todoist project name or id.")
    parser.add_argument("--project-id", help=argparse.SUPPRESS)
    parser.add_argument(
        "--labels",
        action="append",
        help="Comma-separated Todoist labels. Can be repeated.",
    )
    parser.add_argument(
        "--keywords",
        action="append",
        help="Comma-separated keywords added as labels and description keywords.",
    )
    parser.add_argument("--auto-labels", action="store_true", help="Infer labels from content.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Agent-friendly Todoist CLI.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    create_parser = subparsers.add_parser("create", help="Create a Todoist task.")
    add_task_fields(create_parser, content_required=True)
    create_parser.add_argument(
        "--auto-project",
        action="store_true",
        help="Classify into 工作/学习/生活/等待中 by keyword.",
    )
    create_parser.add_argument("--dry-run", action="store_true")
    create_parser.set_defaults(func=command_create)

    quick_parser = subparsers.add_parser(
        "quick-add", help="Create a task through Todoist's official Quick Add parser."
    )
    quick_parser.add_argument("--text", required=True, help="Todoist Quick Add text.")
    quick_parser.add_argument("--note", help="Optional note/comment content.")
    quick_parser.add_argument("--reminder", help="Optional natural-language reminder.")
    quick_parser.add_argument("--auto-reminder", action="store_true")
    quick_parser.add_argument("--meta", action="store_true", help="Return Todoist parsing metadata.")
    quick_parser.add_argument("--dry-run", action="store_true")
    quick_parser.set_defaults(func=command_quick_add)
    list_parser = subparsers.add_parser("list", help="List incomplete tasks.")
    list_parser.add_argument(
        "--scope",
        choices=["today-overdue", "today", "week", "all"],
        default="today-overdue",
    )
    list_parser.add_argument("--today", help="Override local today as YYYY-MM-DD.")
    list_parser.add_argument("--timezone", default=DEFAULT_TIMEZONE)
    list_parser.set_defaults(func=command_list)

    plan_parser = subparsers.add_parser("plan-day", help="Generate a Markdown plan for today.")
    plan_parser.add_argument("--today", help="Override local today as YYYY-MM-DD.")
    plan_parser.add_argument("--timezone", default=DEFAULT_TIMEZONE)
    plan_parser.add_argument("--output", help="Optional Markdown output path.")
    plan_parser.set_defaults(func=command_plan_day)

    review_parser = subparsers.add_parser("review-day", help="Generate a Markdown day review.")
    review_parser.add_argument("--today", help="Override local today as YYYY-MM-DD.")
    review_parser.add_argument("--timezone", default=DEFAULT_TIMEZONE)
    review_parser.add_argument("--output", help="Optional Markdown output path.")
    review_parser.set_defaults(func=command_review_day)

    update_parser = subparsers.add_parser("update", help="Update a Todoist task.")
    update_parser.add_argument("--id", required=True, help="Todoist task id.")
    add_task_fields(update_parser, content_required=False)
    update_parser.add_argument("--dry-run", action="store_true")
    update_parser.set_defaults(func=command_update)

    delete_parser = subparsers.add_parser("delete", help="Delete a Todoist task.")
    delete_parser.add_argument("--id", required=True, help="Todoist task id.")
    delete_parser.set_defaults(func=command_delete)

    ensure_parser = subparsers.add_parser(
        "ensure-projects", help="Create or reuse default Todoist projects."
    )
    ensure_parser.set_defaults(func=command_ensure_projects)

    extract_parser = subparsers.add_parser(
        "extract-actions", help="Extract likely action items from chat text as dry-run JSON."
    )
    extract_parser.add_argument("--text", help="Chat text to inspect.")
    extract_parser.add_argument("--file", help="UTF-8 text/Markdown file to inspect.")
    extract_parser.set_defaults(func=command_extract_actions)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        return args.func(args)
    except (ValueError, TodoistConfigError, TodoistAPIError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except requests.RequestException as exc:
        print(f"Error: network request failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

