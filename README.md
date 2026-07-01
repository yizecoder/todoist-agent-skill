# Todoist Agent Skill

Agent-friendly Todoist automation for creating, listing, updating, deleting, planning, reviewing, and extracting tasks.

## Recommended Agent Routing

If your Agent supports the official Todoist MCP, use the official MCP for standard Todoist operations first. This project is best treated as a workflow layer for custom planning, reviewing, labeling, Markdown export, chat-to-task extraction, and Agent-specific command examples.

Official MCP endpoint:

```text
https://ai.todoist.net/mcp
```

Claude Code example:

```bash
claude mcp add --transport http todoist https://ai.todoist.net/mcp
```

Fallback order:

```text
Official Todoist MCP -> official Todoist CLI -> this repository CLI -> dry-run task drafts
```

## What It Does

- Create Todoist tasks from explicit fields.
- List today and overdue tasks.
- Update or delete tasks by ID.
- Auto-classify tasks into `工作`, `学习`, `生活`, `等待中`.
- Add labels and keywords such as `AI`, `LangChain`, `文档`, `微信生态`, `复盘`, `跟进`.
- Generate Markdown day plans and day reviews.
- Extract likely action items from chat text as dry-run JSON.
- Package the same CLI as a Codex Skill and provide OpenCode command examples.

## Install

```bash
python -m pip install -r requirements.txt
```

Set your Todoist API token:

```bash
export TODOIST_API_TOKEN="your_todoist_api_token"
```

PowerShell:

```powershell
setx TODOIST_API_TOKEN "your_todoist_api_token"
$env:TODOIST_API_TOKEN="your_todoist_api_token"
```

Do not commit `.env` or paste your token into chat.

## CLI Usage

Quick add through Todoist's official parser:

```bash
python cli/todoist_agent.py quick-add --text "明天下午三点整理 AI 学习计划 #学习" --meta
```

Create a task:

```bash
python cli/todoist_agent.py create --content "看完 LangChain 文档" --due-datetime "2026-07-03T23:59:00+08:00" --auto-project --auto-labels
```

Create with labels and keywords:

```bash
python cli/todoist_agent.py create --content "整理 AI 学习计划" --keywords "AI,LangChain,文档" --auto-project --auto-labels
```

List today and overdue tasks:

```bash
python cli/todoist_agent.py list --scope today-overdue
```

Generate a day plan:

```bash
python cli/todoist_agent.py plan-day --output outputs/todoist-plan.md
```

Generate a day review:

```bash
python cli/todoist_agent.py review-day --output outputs/todoist-review.md
```

Update a task:

```bash
python cli/todoist_agent.py update --id TASK_ID --description "关键词：AI、LangChain"
```

Delete a task:

```bash
python cli/todoist_agent.py delete --id TASK_ID
```

Extract action items from chat text without writing to Todoist:

```bash
python cli/todoist_agent.py extract-actions --text "明天要做：整理 AI 学习计划
跟进张三反馈方案"
```

## Codex Skill

Copy the `skill` directory to your Codex skills directory as `todoist-agent`, for example:

```text
~/.codex/skills/todoist-agent
```

The Skill uses the bundled script:

```text
skill/scripts/todoist_agent.py
```

## OpenCode

The `opencode/commands` folder contains example commands. Adapt paths to your own OpenCode config directory and local repository path.

## Notes

- The CLI expects explicit dates. Let your Agent convert natural language such as `明天下午三点` into an ISO 8601 datetime before calling the CLI.
- If Todoist project creation hits account limits, the CLI falls back to Inbox or labels where possible.
- The public version contains no personal task data, tokens, or company-specific APIs.


## Claude Code

Use the official Todoist MCP for standard operations when possible. Use `claude-code/CLAUDE.md` and `claude-code/commands/` when you want this repository's workflow commands such as `plan-day`, `review-day`, and `extract-actions`.
