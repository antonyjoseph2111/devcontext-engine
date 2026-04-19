# API Reference

Base URL:

```txt
http://127.0.0.1:8000
```

## Health

```txt
GET /health
```

Returns service status and database path.

## Runtime

```txt
GET /api/runtime
```

Returns default local paths used by the dashboard.

## Projects

```txt
GET /api/projects
```

List remembered projects.

```txt
POST /api/projects
```

Create a project memory.

Request:

```json
{
  "name": "Demo",
  "root_path": "C:\\path\\to\\repo"
}
```

```txt
GET /api/projects/{project_id}
```

Return one project.

## Ingestion

```txt
POST /api/projects/{project_id}/ingest
```

Request:

```json
{
  "root_path": null,
  "force": false
}
```

Response includes scanned files, skipped files, upserted entities, upserted relationships, upserted documents, event count, and duration.

## Query

```txt
POST /api/projects/{project_id}/query
```

Request:

```json
{
  "query": "add refresh tokens",
  "max_context_items": 12
}
```

Response:

```json
{
  "intent": "modify_authentication",
  "summary": "Intent looks like modify authentication.",
  "relevant_files": [],
  "entities": [],
  "relationships": [],
  "decisions": [],
  "warnings": [],
  "memory_layers": {
    "short_term": [],
    "mid_term": [],
    "long_term": []
  },
  "prompt_brief": "DevContext memory brief..."
}
```

## Decisions

```txt
POST /api/projects/{project_id}/decisions
```

Request:

```json
{
  "title": "Use JWT for authentication",
  "reason": "Stateless tokens fit the API design.",
  "alternatives": ["server sessions"],
  "related_entities": ["Auth System"],
  "status": "active"
}
```

```txt
GET /api/projects/{project_id}/decisions
```

List decisions.

## Entities

```txt
GET /api/projects/{project_id}/entities
```

List extracted entities.

## Relationships

```txt
GET /api/projects/{project_id}/relationships
```

List graph relationships.

## Events

```txt
GET /api/projects/{project_id}/events
```

List memory events.

## Onboarding

```txt
GET /api/projects/{project_id}/onboarding
```

Returns generated Markdown that explains the project to a new developer.
