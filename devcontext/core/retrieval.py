from __future__ import annotations

from collections import defaultdict

from devcontext.core.models import ContextPack, Decision, Entity, RelevantFile
from devcontext.memory.search import LocalSearchIndex, tokenize
from devcontext.memory.sqlite_store import SQLiteStore


class RetrievalEngine:
    def __init__(self, store: SQLiteStore):
        self.store = store
        self.search_index = LocalSearchIndex(store)

    def build_context_pack(self, project_id: str, query: str, max_items: int = 12) -> ContextPack:
        intent = detect_intent(query)
        hits = self.search_index.search(project_id, query, limit=max_items * 2)
        entity_ids = [hit.document.ref_id for hit in hits if hit.document.kind == "entity"]
        entities = self.store.get_entities_by_ids(entity_ids)
        entities = self._merge_entities(entities, hits, max_items)

        relationships = self.store.get_relationships_for_entities(project_id, [entity.id for entity in entities])
        related_ids = []
        for relationship in relationships:
            related_ids.append(relationship.source_entity_id)
            related_ids.append(relationship.target_entity_id)
        related_entities = self.store.get_entities_by_ids(related_ids)
        entities = self._dedupe_entities([*entities, *related_entities])[:max_items]

        decisions = self._rank_decisions(project_id, query, entities)[: max(3, max_items // 3)]
        relevant_files = self._rank_files(hits, entities)[: max_items]
        warnings = self._warnings(query, decisions)
        memory_layers = self._memory_layers(project_id, entities, decisions)
        summary = self._summary(intent, relevant_files, entities, decisions)
        prompt_brief = self._prompt_brief(query, intent, relevant_files, entities, decisions, warnings, memory_layers)
        return ContextPack(
            intent=intent,
            summary=summary,
            relevant_files=relevant_files,
            entities=entities,
            relationships=relationships[:max_items],
            decisions=decisions,
            warnings=warnings,
            memory_layers=memory_layers,
            prompt_brief=prompt_brief,
        )

    def _merge_entities(self, entities: list[Entity], hits, max_items: int) -> list[Entity]:
        if len(entities) >= max_items:
            return entities[:max_items]
        file_refs = [hit.document.ref_id for hit in hits if hit.document.kind == "file"]
        extra = self.store.get_entities_by_ids(file_refs)
        return self._dedupe_entities([*entities, *extra])[:max_items]

    def _rank_files(self, hits, entities: list[Entity]) -> list[RelevantFile]:
        scores: dict[str, float] = defaultdict(float)
        reasons: dict[str, list[str]] = defaultdict(list)
        for hit in hits:
            if hit.document.file_path:
                scores[hit.document.file_path] += hit.score
                reasons[hit.document.file_path].append(hit.reason)
        for entity in entities:
            if entity.file_path:
                scores[entity.file_path] += 1.0
                reasons[entity.file_path].append(f"contains {entity.name}")
        ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
        return [
            RelevantFile(path=path, score=round(score, 3), reason="; ".join(dict.fromkeys(reasons[path]))[:180])
            for path, score in ranked
        ]

    def _rank_decisions(self, project_id: str, query: str, entities: list[Entity]) -> list[Decision]:
        decisions = self.store.get_decisions(project_id)
        if not decisions:
            return []
        query_terms = set(tokenize(query))
        entity_names = {entity.name.lower() for entity in entities}
        scored = []
        for decision in decisions:
            haystack = " ".join([decision.title, decision.reason, *decision.alternatives, *decision.related_entities]).lower()
            terms = set(tokenize(haystack))
            score = len(query_terms & terms) * 2.0
            score += sum(1.5 for name in entity_names if name and name in haystack)
            score += 1.0 if decision.status.value == "active" else 0.2
            if score > 0:
                scored.append((score, decision))
        scored.sort(key=lambda item: item[0], reverse=True)
        return [decision for _, decision in scored]

    def _warnings(self, query: str, decisions: list[Decision]) -> list[str]:
        lower_query = query.lower()
        warnings = []
        for decision in decisions:
            decision_text = f"{decision.title} {decision.reason} {' '.join(decision.alternatives)}".lower()
            if "session" in lower_query and "jwt" in decision_text and decision.status.value == "active":
                warnings.append(
                    f"Potential conflict: active decision '{decision.title}' mentions JWT while this request references sessions."
                )
            if "replace" in lower_query and decision.status.value == "active":
                warnings.append(f"Check active decision before replacing: {decision.title}.")
        return list(dict.fromkeys(warnings))

    def _memory_layers(self, project_id: str, entities: list[Entity], decisions: list[Decision]) -> dict[str, list[str]]:
        events = self.store.get_events(project_id, limit=8)
        features = [entity.name for entity in entities if entity.type.value == "feature"]
        files = [entity.file_path for entity in entities if entity.file_path]
        return {
            "short_term": [event.description for event in events[:5]],
            "mid_term": list(dict.fromkeys([*features, *[file for file in files if file]]))[:8],
            "long_term": [f"{decision.title}: {decision.reason}" for decision in decisions[:5]],
        }

    def _summary(
        self,
        intent: str,
        relevant_files: list[RelevantFile],
        entities: list[Entity],
        decisions: list[Decision],
    ) -> str:
        pieces = [f"Intent looks like {intent.replace('_', ' ')}."]
        if relevant_files:
            pieces.append(f"Most relevant file: {relevant_files[0].path}.")
        if entities:
            pieces.append(f"Key entity: {entities[0].name}.")
        if decisions:
            pieces.append(f"Relevant decision: {decisions[0].title}.")
        return " ".join(pieces)

    def _prompt_brief(
        self,
        query: str,
        intent: str,
        files: list[RelevantFile],
        entities: list[Entity],
        decisions: list[Decision],
        warnings: list[str],
        memory_layers: dict[str, list[str]],
    ) -> str:
        lines = [
            "DevContext memory brief",
            f"User request: {query}",
            f"Intent: {intent}",
        ]
        if files:
            lines.append("Relevant files:")
            lines.extend(f"- {item.path}: {item.reason}" for item in files[:8])
        if entities:
            lines.append("Relevant entities:")
            lines.extend(f"- {entity.type.value} {entity.name}: {entity.summary}" for entity in entities[:8])
        if decisions:
            lines.append("Relevant decisions:")
            lines.extend(f"- {decision.title}: {decision.reason}" for decision in decisions[:5])
        if memory_layers:
            lines.append("Memory layers:")
            for layer, values in memory_layers.items():
                if values:
                    lines.append(f"- {layer}: {'; '.join(values[:4])}")
        if warnings:
            lines.append("Warnings:")
            lines.extend(f"- {warning}" for warning in warnings)
        return "\n".join(lines)

    def _dedupe_entities(self, entities: list[Entity]) -> list[Entity]:
        deduped = []
        seen = set()
        for entity in entities:
            if entity.id in seen:
                continue
            seen.add(entity.id)
            deduped.append(entity)
        return deduped


def detect_intent(query: str) -> str:
    text = query.lower()
    if any(word in text for word in ["auth", "jwt", "oauth", "login", "token", "session"]):
        return "modify_authentication"
    if any(word in text for word in ["database", "schema", "migration", "model", "sql"]):
        return "modify_data_model"
    if any(word in text for word in ["route", "endpoint", "api", "controller"]):
        return "modify_api"
    if any(word in text for word in ["test", "coverage", "spec"]):
        return "improve_tests"
    if any(word in text for word in ["why", "decision", "choose", "chosen"]):
        return "explain_decision"
    if any(word in text for word in ["refactor", "rename", "cleanup"]):
        return "refactor_code"
    return "general_code_context"
