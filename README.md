# DevContext Engine

DevContext Engine is a local-first persistent memory layer for AI coding tools. It ingests a codebase, extracts a structured project model, stores architecture decisions, tracks memory changes over time, and returns compact context packs that help an assistant work with the project like a teammate.

Most AI coding tools remember chat. DevContext remembers the project.

## Highlights

- Persistent project memory backed by SQLite.
- Knowledge graph entities for modules, functions, classes, API routes, dependencies, features, tests, and data models.
- Relationship graph for containment, dependencies, implementation links, and related entities.
- Decision memory that captures why choices were made, not only what exists.
- Hybrid retrieval that combines lexical matching, semantic-style expansion, graph context, decision context, and recent memory events.
- Memory diff events when files add or remove remembered entities.
- Python parser with FastAPI route detection.
- TypeScript and JavaScript parser with imports, functions, classes, and route hints.
- FastAPI backend, CLI, and local dashboard.
- Onboarding brief generation for new developers.
- Polling watcher for continuous local memory updates.

## Demo Flow

1. Create a project memory record.
2. Ingest a codebase.
3. Log a decision such as "Use JWT for authentication."
4. Ask "add refresh tokens."
5. DevContext returns the relevant auth files, entities, decisions, warnings, and a prompt-ready memory brief.

## Installation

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

Install the project:

```powershell
python -m pip install -e .
```

For development helpers:

```powershell
python -m pip install -e ".[dev]"
```

## Run The Dashboard

```powershell
python -m uvicorn devcontext.app.main:app --reload
```

Open:

```txt
http://127.0.0.1:8000
```

The dashboard lets you:

- Create or select a project memory.
- Ingest a project root.
- Ask for a context pack.
- Log decisions.
- Inspect relevant files, entities, decisions, and events.

## CLI Usage

Create a memory project:

```powershell
python -m devcontext.cli create "My Project" "C:\path\to\project"
```

List projects:

```powershell
python -m devcontext.cli projects
```

Ingest code:

```powershell
python -m devcontext.cli ingest <project-id>
```

Force a full re-ingest:

```powershell
python -m devcontext.cli ingest <project-id> --force
```

Log a decision:

```powershell
python -m devcontext.cli decision <project-id> "Use JWT for authentication" "Stateless tokens fit the API design." --alternative "server sessions" --related "Auth System"
```

Query memory:

```powershell
python -m devcontext.cli query <project-id> "add refresh tokens"
```

Generate onboarding docs:

```powershell
python -m devcontext.cli onboarding <project-id>
```

Continuously watch for changes:

```powershell
python -m devcontext.cli watch <project-id> --interval 3
```

## API Usage

Health check:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
```

Create a project:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/projects `
  -Method Post `
  -ContentType "application/json" `
  -Body '{"name":"Demo","root_path":"C:\\path\\to\\repo"}'
```

Ingest:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/projects/<project-id>/ingest `
  -Method Post `
  -ContentType "application/json" `
  -Body '{"force":false}'
```

Query:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/projects/<project-id>/query `
  -Method Post `
  -ContentType "application/json" `
  -Body '{"query":"add refresh tokens","max_context_items":12}'
```

See [docs/API.md](docs/API.md) for the route reference.

## Memory Model

DevContext stores memory in layers:

- Short-term: recent memory events and current changes.
- Mid-term: active features, files, and implementation surfaces.
- Long-term: architecture decisions, stable project structure, and repeated patterns.

The context pack returned by `/query` includes:

- intent
- summary
- relevant files
- entities
- relationships
- decisions
- warnings
- memory layers
- prompt brief

## Data Storage

By default, memory is stored at:

```txt
.devcontext/devcontext.sqlite3
```

Override it with:

```powershell
$env:DEVCONTEXT_DB_PATH = "C:\path\to\devcontext.sqlite3"
```

Runtime memory files are intentionally ignored by git.

## Tests

```powershell
python -m unittest discover -s tests -v
python -m compileall devcontext tests
```

## Architecture

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Roadmap

- Chroma adapter for real embedding search.
- Neo4j adapter for larger graph workloads.
- Tree-sitter parsers for broader language support.
- Git branch-aware memory.
- Commit hook or GitHub Action that updates memory after changes.
- Decision conflict detection with developer confirmation.
- Authentication for shared team deployments.

## License

MIT. See [LICENSE](LICENSE).
