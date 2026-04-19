# Usage Guide

This guide walks through the most common DevContext workflow.

## 1. Start The Server

```powershell
python -m uvicorn devcontext.app.main:app --reload
```

Open:

```txt
http://127.0.0.1:8000
```

## 2. Create Project Memory

In the dashboard:

1. Enter a project name.
2. Enter the root path of the codebase.
3. Click `Create memory`.

From the CLI:

```powershell
python -m devcontext.cli create "Demo API" "C:\Users\you\code\demo-api"
```

## 3. Ingest The Codebase

In the dashboard, click `Ingest codebase`.

From the CLI:

```powershell
python -m devcontext.cli ingest <project-id>
```

Use `--force` when you want a full re-scan:

```powershell
python -m devcontext.cli ingest <project-id> --force
```

## 4. Log Decisions

Good decisions explain tradeoffs:

```powershell
python -m devcontext.cli decision <project-id> `
  "Use FastAPI" `
  "Async support and type-friendly request models fit the product direction." `
  --alternative "Flask"
```

## 5. Ask For Context

```powershell
python -m devcontext.cli query <project-id> "add refresh tokens"
```

The response includes:

- relevant files
- related entities
- architecture decisions
- memory warnings
- prompt-ready context

## 6. Watch For Changes

```powershell
python -m devcontext.cli watch <project-id> --interval 3
```

This re-ingests when supported source files change.

## 7. Generate Onboarding Docs

```powershell
python -m devcontext.cli onboarding <project-id>
```

This produces a Markdown brief with the project structure, features, routes, decisions, and key files.
