# Architecture

DevContext Engine is organized around a simple loop:

```txt
project files -> parser -> entities and relationships -> persistent memory -> context retrieval
```

## Components

### FastAPI App

The API lives in `devcontext/app` and `devcontext/api`.

It exposes project creation, ingestion, query, decision logging, entity inspection, relationship inspection, memory events, runtime details, and onboarding docs.

### SQLite Store

`devcontext/memory/sqlite_store.py` is the durable memory layer.

It stores:

- projects
- entities
- relationships
- decisions
- documents
- memory events
- file scan hashes

SQLite keeps the MVP easy to run locally while still modeling graph-like data clearly.

### Parsers

Parsers live in `devcontext/parsers`.

Current parsers:

- Python parser using the standard `ast` module.
- TypeScript/JavaScript parser using lightweight pattern extraction.

The Python parser detects:

- modules
- imports and dependencies
- functions
- classes
- database-model hints
- FastAPI-style routes
- feature hints

The TypeScript parser detects:

- modules
- imports
- functions
- arrow functions
- classes
- Express-style routes

### Ingestion Engine

`devcontext/core/ingestion.py` walks a project root, ignores generated folders, hashes files, skips unchanged files, parses supported source files, and updates memory.

It also creates diff events such as:

- `file_indexed`
- `memory_added`
- `memory_removed`
- `ingest_completed`

### Retrieval Engine

`devcontext/core/retrieval.py` builds context packs.

It combines:

- query intent detection
- local search index hits
- graph relationships
- decision ranking
- relevant file ranking
- memory-layer summaries
- conflict warnings

### Local Search

`devcontext/memory/search.py` is a deterministic local search index. It uses tokenization, TF-style ranking, title boosts, and synonym expansion. This keeps the app dependency-light.

A future Chroma adapter can replace or augment this module.

### Dashboard

The dashboard lives in `devcontext/static`.

It is intentionally simple:

- HTML
- CSS
- vanilla JavaScript

No frontend build step is required.

### CLI

`devcontext/cli.py` exposes the same core operations for terminal workflows:

- create
- projects
- ingest
- decision
- query
- watch
- onboarding

### Watcher

`devcontext/watcher/file_watcher.py` provides a polling watcher. It hashes supported source files and triggers ingestion when the snapshot changes.

## Data Flow

```txt
User creates project
        |
        v
Project root is scanned
        |
        v
Parser extracts entities, relationships, and documents
        |
        v
SQLite store persists memory
        |
        v
User logs decisions
        |
        v
Query engine ranks documents, graph context, and decisions
        |
        v
Context pack is returned to the dashboard, CLI, or AI assistant
```

## Why SQLite First

Neo4j and Chroma are good future upgrades, but SQLite makes the project easy to clone, run, test, and demo without external services.

The design keeps those future integrations straightforward:

- Replace relationship queries with a graph-store adapter.
- Replace local search with a vector-store adapter.
- Keep the API response shape stable.
