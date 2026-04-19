from __future__ import annotations

from collections import Counter, defaultdict

from devcontext.memory.sqlite_store import SQLiteStore


class OnboardingBuilder:
    def __init__(self, store: SQLiteStore):
        self.store = store

    def build_markdown(self, project_id: str) -> str:
        project = self.store.get_project(project_id)
        if not project:
            return "# Project Not Found\n"

        entities = self.store.get_entities(project_id, limit=1000)
        decisions = self.store.get_decisions(project_id, limit=100)
        relationships = self.store.get_relationships(project_id, limit=1000)

        by_type = Counter(entity.type.value for entity in entities)
        by_file: dict[str, list[str]] = defaultdict(list)
        features = []
        routes = []
        for entity in entities:
            if entity.file_path:
                by_file[entity.file_path].append(f"{entity.type.value}: {entity.name}")
            if entity.type.value == "feature":
                features.append(entity)
            if entity.type.value == "api_route":
                routes.append(entity)

        lines = [
            f"# {project.name} Onboarding",
            "",
            "## Mental Model",
            f"- Root path: `{project.root_path}`",
            f"- Remembered entities: {len(entities)}",
            f"- Relationships: {len(relationships)}",
            f"- Architecture decisions: {len(decisions)}",
            "",
            "## Entity Mix",
        ]
        lines.extend(f"- {kind}: {count}" for kind, count in by_type.most_common())

        if features:
            lines.extend(["", "## Features"])
            lines.extend(f"- {feature.name}: {feature.summary}" for feature in features[:15])

        if routes:
            lines.extend(["", "## API Routes"])
            lines.extend(f"- {route.name}: {route.summary}" for route in routes[:25])

        if decisions:
            lines.extend(["", "## Decisions"])
            lines.extend(f"- {decision.title}: {decision.reason}" for decision in decisions[:25])

        if by_file:
            lines.extend(["", "## Key Files"])
            for path, names in sorted(by_file.items())[:30]:
                lines.append(f"- `{path}`: {', '.join(names[:8])}")

        lines.extend(
            [
                "",
                "## How To Use This Memory",
                "- Ask implementation questions through `/api/projects/{project_id}/query`.",
                "- Add new architecture decisions when tradeoffs matter.",
                "- Re-ingest after significant code changes or run `devcontext watch`.",
            ]
        )
        return "\n".join(lines)
