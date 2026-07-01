# /todo-add

Create a Todoist task using the repository CLI.

Ask the agent to:

1. Parse the user's request into explicit fields.
2. Convert relative dates into ISO 8601 datetime.
3. Run:

```bash
python cli/todoist_agent.py create --content "<task>" --due-datetime "<iso_datetime>" --auto-project --auto-labels
```

Never print `TODOIST_API_TOKEN`.
