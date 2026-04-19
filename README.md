<p align="center">
  <img src="docs/assets/devcontext-banner.svg" alt="DevContext Engine - persistent AI memory for coding agents" width="100%">
</p>

<h1 align="center">DevContext Engine</h1>

<p align="center">
  <strong>Persistent developer-aware memory for AI coding agents.</strong>
  <br>
  Build a living project knowledge graph, decision log, and context retrieval layer for real codebases.
</p>

<p align="center">
  <a href="https://github.com/antonyjoseph2111/devcontext-engine/actions/workflows/ci.yml"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/antonyjoseph2111/devcontext-engine/ci.yml?branch=main&label=tests"></a>
  <a href="https://github.com/antonyjoseph2111/devcontext-engine/blob/main/LICENSE"><img alt="License" src="https://img.shields.io/github/license/antonyjoseph2111/devcontext-engine"></a>
  <img alt="Python" src="https://img.shields.io/badge/python-3.11%2B-2f7d57">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-ready-009688">
  <img alt="Local first" src="https://img.shields.io/badge/local--first-SQLite-c18b2c">
  <img alt="AI agents" src="https://img.shields.io/badge/AI%20agents-memory-c95845">
</p>

<p align="center">
  <a href="#quick-start">Quick Start</a> |
  <a href="#why-devcontext">Why DevContext?</a> |
  <a href="#features">Features</a> |
  <a href="docs/API.md">API</a> |
  <a href="docs/ARCHITECTURE.md">Architecture</a> |
  <a href="docs/USAGE.md">Usage Guide</a>
</p>

> Most AI coding tools remember chat history. DevContext remembers the project.

DevContext Engine is an open-source, local-first memory system for AI coding assistants, coding agents, and developer tools. It ingests a repository, extracts structured code intelligence, stores architecture decisions, tracks memory changes, and returns compact context packs that can be injected into LLM prompts.

Use it when you want an AI assistant that understands project structure, code ownership, design decisions, API routes, dependencies, and the reasons behind previous choices.

## Why DevContext?

AI coding tools often fail because they retrieve raw files without understanding the project. DevContext gives them a durable project memory:

| Problem | DevContext Answer |
| --- | --- |
| The assistant forgets architecture choices | Decision memory records reasons, alternatives, and status |
| RAG dumps too much code into prompts | Context packs rank only high-signal entities, files, and decisions |
| Codebase search has no structure | Knowledge graph entities and relationships model the project |
| Project assumptions become stale | Memory diff events track added and removed entities |
| New developers need context fast | Onboarding briefs explain features, routes, files, and decisions |

## Features

- **AI coding agent memory** for local and self-hosted developer workflows.
- **Project knowledge graph** for modules, functions, classes, API routes, dependencies, features, tests, and data models.
- **Architecture decision records** that capture why decisions were made.
- **Hybrid context retrieval** with intent detection, lexical search, synonym expansion, graph context, and decision ranking.
- **Memory layers** for short-term events, mid-term active work, and long-term decisions.
- **Memory diffing** that detects remembered entities added or removed after code changes.
- **FastAPI backend** with clean API routes for integrations.
- **Local dashboard** for project creation, ingestion, querying, and decision logging.
- **CLI workflow** for terminal-first developers.
- **Python parser** with FastAPI route detection.
- **TypeScript and JavaScript parser** with imports, functions, classes, and route hints.
- **SQLite persistence** with no external database required.

## Quick Start

Clone the repository:

```powershell
git clone https://github.com/antonyjoseph2111/devcontext-engine.git
cd devcontext-engine
```

Create and activate a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install:

```powershell
python -m pip install -e .
```

Run the dashboard:

```powershell
python -m uvicorn devcontext.app.main:app --reload
```

Open:

```txt
http://127.0.0.1:8000
```

## Five-Minute Demo

Create memory for a project:

```powershell
python -m devcontext.cli create "Demo API" "C:\path\to\project"
```

Ingest the codebase:

```powershell
python -m devcontext.cli ingest <project-id>
```

Log a decision:

```powershell
python -m devcontext.cli decision <project-id> "Use JWT for authentication" "Stateless tokens fit the API design." --alternative "server sessions" --related "Auth System"
```

Ask for context:

```powershell
python -m devcontext.cli query <project-id> "add refresh tokens"
```

DevContext returns relevant files, related entities, architecture decisions, warnings, memory layers, and a prompt-ready brief.

## Example Context Pack

```json
{
  "intent": "modify_authentication",
  "summary": "Intent looks like modify authentication. Most relevant file: auth.py.",
  "relevant_files": [
    {
      "path": "auth.py",
      "score": 12.4,
      "reason": "matched auth, jwt, token; contains POST /auth/login"
    }
  ],
  "decisions": [
    {
      "title": "Use JWT for authentication",
      "reason": "Stateless tokens fit the API design.",
      "status": "active"
    }
  ],
  "warnings": [],
  "prompt_brief": "DevContext memory brief..."
}
```

## CLI Commands

```powershell
python -m devcontext.cli projects
python -m devcontext.cli ingest <project-id> --force
python -m devcontext.cli query <project-id> "where is auth implemented?"
python -m devcontext.cli onboarding <project-id>
python -m devcontext.cli watch <project-id> --interval 3
```

## API Usage

Start the server:

```powershell
python -m uvicorn devcontext.app.main:app --reload
```

Query memory:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/projects/<project-id>/query `
  -Method Post `
  -ContentType "application/json" `
  -Body '{"query":"add refresh tokens","max_context_items":12}'
```

See [docs/API.md](docs/API.md) for the full route reference.

## Architecture

```mermaid
flowchart TD
    A["Project files"] --> B["Ingestion engine"]
    B --> C["Python and JS/TS parsers"]
    C --> D["Entities and relationships"]
    D --> E["SQLite memory store"]
    F["Decision logger"] --> E
    E --> G["Hybrid retrieval engine"]
    H["User request"] --> G
    G --> I["Context pack"]
    I --> J["AI coding assistant"]
```

More detail: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)

## What Makes It Different?

DevContext is not just a vector search wrapper. It combines:

- structured code understanding
- decision memory
- graph relationships
- retrieval ranking
- stale-memory detection
- onboarding generation

That makes it useful for AI coding assistants, autonomous software agents, repo analysis tools, internal developer platforms, and research prototypes around persistent LLM memory.

## Roadmap

- Chroma adapter for production embedding search.
- Neo4j adapter for larger graph workloads.
- Tree-sitter parsers for broader language support.
- Git branch-aware memory.
- Commit hooks and GitHub Actions that update memory after changes.
- Decision conflict detection with developer confirmation.
- Authentication for shared team deployments.

## Keywords

AI coding assistant memory, coding agent memory, developer tools, codebase intelligence, local-first RAG, project knowledge graph, LLM memory, architecture decision records, semantic code search, FastAPI developer tool, SQLite knowledge graph, autonomous coding agents.

## Contributing

Contributions are welcome. Good first areas:

- add parser coverage for more languages
- improve relationship extraction
- add Chroma or Neo4j adapters
- improve the dashboard
- add screenshots and demo recordings

See [CONTRIBUTING.md](CONTRIBUTING.md).

## Support

If this project is useful, starring the repo helps more developers find it.

## License

MIT. See [LICENSE](LICENSE).
