# Todoist Agent Instructions for Claude Code

Prefer the official Todoist MCP for standard Todoist operations when it is configured:

```bash
claude mcp add --transport http todoist https://ai.todoist.net/mcp
```

Use this repository CLI when the user asks for workflow-layer behavior such as day planning, daily review, auto labels, keyword handling, Markdown export, or chat-to-task extraction.

Rules:

- Never ask the user to paste `TODOIST_API_TOKEN` into chat.
- Convert relative dates into explicit dates before calling `create`.
- Use `quick-add` when the user wants Todoist's own natural-language parser.
- Use `extract-actions` as dry-run first; ask for confirmation before batch creation.
- Summarize returned JSON instead of pasting raw logs unless debugging.

Examples:

```bash
python cli/todoist_agent.py quick-add --text "明天下午三点整理 AI 学习计划 #学习" --meta
python cli/todoist_agent.py list --scope today-overdue
python cli/todoist_agent.py plan-day
python cli/todoist_agent.py review-day
python cli/todoist_agent.py extract-actions --text "明天要做：整理 AI 学习计划"
```
