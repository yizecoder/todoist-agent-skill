---
name: todoist-agent
description: Manage Todoist tasks through a bundled Python CLI. Use when the user asks to add, list, update, delete, schedule, reschedule, classify, label, plan, review, or extract Todoist tasks from chat, including Chinese requests such as "帮我明天下午三点加个待办", "我今天有什么待办", "生成今日计划", "做一下每日复盘", "从刚才聊天里提取待办", or "删除这个测试任务".
---

# Todoist Agent

Prefer the official Todoist MCP for standard Todoist operations when it is configured. Use the bundled CLI at `scripts/todoist_agent.py` for workflow-layer behavior such as planning, reviewing, labels, Markdown export, and chat-to-task extraction. Never ask the user to paste the Todoist API token into chat. Read it from `TODOIST_API_TOKEN`.

## Workflow

1. Parse the user's natural-language request into explicit task fields.
2. Convert relative dates into absolute dates using the current date and the user's timezone.
3. Call the CLI with explicit arguments.
4. Summarize the created, updated, deleted, listed, planned, or reviewed tasks.

The CLI expects explicit dates. Do not pass Chinese relative dates such as `明天` or `周五前` directly to Todoist.

## Commands

Quick add through Todoist's official parser:

```bash
python scripts/todoist_agent.py quick-add --text "明天下午三点整理 AI 学习计划 #学习" --meta
```

Create a task:

```bash
python scripts/todoist_agent.py create --content "整理 AI 学习计划" --due-datetime "2026-07-02T15:00:00+08:00" --auto-project --auto-labels
```

List today and overdue tasks:

```bash
python scripts/todoist_agent.py list --scope today-overdue
```

Generate a day plan:

```bash
python scripts/todoist_agent.py plan-day
```

Generate a day review:

```bash
python scripts/todoist_agent.py review-day
```

Extract action items from chat text as dry-run JSON:

```bash
python scripts/todoist_agent.py extract-actions --text "明天要做：整理 AI 学习计划"
```

## Routing Priority

1. Official MCP available: use it for standard Todoist create/list/update/delete operations.
2. Local CLI available: use this bundled CLI for workflow-layer behavior and fallback task operations.
3. No write-capable backend: produce dry-run task drafts and ask the user to configure access.

## Behavior Rules

- Use `--auto-project` when the user does not specify a project and the task can be classified.
- Use `--auto-labels` for normal task creation; use `--keywords` when the user explicitly gives keywords.
- Use `list --scope today-overdue` for "今天有什么待办" unless the user asks for a narrower range.
- Use `plan-day` for "今日计划"; use `review-day` for "每日复盘".
- Use `extract-actions` as a dry-run first when converting a chat transcript into tasks; ask for confirmation before batch creation.
- Prefer updating the existing task when the user says "刚刚那个", using the latest known task ID from the conversation.
- Do not print or store `TODOIST_API_TOKEN`.

For CLI details and field conventions, read `references/todoist-cli.md` only when needed.

