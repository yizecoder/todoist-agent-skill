# /todo-add

Prefer the official Todoist MCP if configured. Otherwise use Todoist Quick Add through the repository CLI:

```bash
python cli/todoist_agent.py quick-add --text "<Todoist quick add text>" --meta
```

Use `create --auto-project --auto-labels` only when the task fields are already explicit.
