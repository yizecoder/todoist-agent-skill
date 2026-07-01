# Todoist CLI Reference

The bundled CLI is the stable interface for agents. It returns JSON and reads `TODOIST_API_TOKEN` from the environment.

## Subcommands

- `quick-add`: Create a task through Todoist's official Quick Add parser. Required: `--text`. Optional: `--note`, `--reminder`, `--auto-reminder`, `--meta`, `--dry-run`.

- `create`: Create a task. Required: `--content`. Optional: `--due-date`, `--due-datetime`, `--description`, `--priority`, `--project`, `--labels`, `--keywords`, `--auto-project`, `--auto-labels`, `--dry-run`.
- `list`: List incomplete tasks. Default: `--scope today-overdue`. Other scopes: `today`, `week`, `all`.
- `update`: Update a task by `--id`. Supports content, description, due date, due datetime, priority, labels, keywords, and project.
- `delete`: Delete a task by `--id`.
- `plan-day`: Generate a Markdown day plan from today and overdue tasks.
- `review-day`: Generate a Markdown day review from pending tasks and readable completed tasks.
- `extract-actions`: Extract likely action items from chat text as dry-run JSON.
- `ensure-projects`: Create or reuse `工作`, `学习`, `生活`, `等待中`.

## Date Handling

Convert relative time before calling the CLI.

Examples:

- On `2026-07-01`, `明天下午三点` becomes `2026-07-02T15:00:00+08:00`.
- On `2026-07-01`, `周五前` becomes `2026-07-03T23:59:00+08:00`.
- For all-day due dates, use `--due-date YYYY-MM-DD`.

## Classification

- `学习`: AI, LangChain, 文档, 学习, 课程, 论文, 教程
- `工作`: 会议, 方案, 客户, 项目, 报表, 数据分析
- `生活`: 买, 缴费, 体检, 家里, 生活, 下单, 电瓶车
- `等待中`: 等, 等待, 跟进, 回复, 反馈

## Labels and Keywords

Use `--auto-labels` for normal task creation. Use `--keywords "AI,LangChain,文档"` when the user explicitly provides keywords. Keywords are added both as labels and as a `关键词：...` description line.

## Official Todoist MCP

Prefer https://ai.todoist.net/mcp for standard Todoist operations when the host Agent supports MCP. Use this CLI for workflow features and shell-based fallback.

