from __future__ import annotations

import re
from pathlib import Path

from devcontext.core.models import Document, Entity, EntityType, ParseOutput, RelationType, Relationship, utc_now
from devcontext.memory.ids import stable_id
from devcontext.parsers.base import CodeParser


IMPORT_RE = re.compile(r"import\s+(?:.+?\s+from\s+)?['\"]([^'\"]+)['\"]")
FUNCTION_RE = re.compile(r"(?:export\s+)?(?:async\s+)?function\s+([A-Za-z_$][\w$]*)\s*\(([^)]*)\)")
ARROW_RE = re.compile(r"(?:export\s+)?(?:const|let)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?\(([^)]*)\)\s*=>")
CLASS_RE = re.compile(r"(?:export\s+)?class\s+([A-Za-z_$][\w$]*)(?:\s+extends\s+([A-Za-z_$][\w$]*))?")
ROUTE_RE = re.compile(r"\b(?:app|router)\.(get|post|put|patch|delete)\s*\(\s*['\"]([^'\"]+)['\"]")


class TypeScriptParser(CodeParser):
    extensions = {".ts", ".tsx", ".js", ".jsx"}

    def parse(self, project_id: str, root_path: Path, file_path: Path, source: str) -> ParseOutput:
        rel_path = file_path.relative_to(root_path).as_posix()
        module_name = rel_path.rsplit(".", 1)[0].replace("/", ".")
        module_id = stable_id("ent", project_id, EntityType.MODULE.value, module_name, rel_path)
        module = Entity(
            id=module_id,
            project_id=project_id,
            type=EntityType.MODULE,
            name=module_name,
            file_path=rel_path,
            start_line=1,
            end_line=max(1, len(source.splitlines())),
            summary=f"TypeScript or JavaScript module {module_name}.",
            metadata={"language": "typescript"},
            updated_at=utc_now(),
        )

        entities = [module]
        relationships: list[Relationship] = []
        documents: list[Document] = []

        for imported in sorted(set(self._top_level_package(match.group(1)) for match in IMPORT_RE.finditer(source))):
            dep_id = stable_id("ent", project_id, EntityType.DEPENDENCY.value, imported)
            dependency = Entity(
                id=dep_id,
                project_id=project_id,
                type=EntityType.DEPENDENCY,
                name=imported,
                summary=f"Imported JavaScript dependency {imported}.",
                metadata={"language": "typescript"},
                updated_at=utc_now(),
            )
            entities.append(dependency)
            relationships.append(
                Relationship(
                    id=stable_id("rel", project_id, module_id, RelationType.DEPENDS_ON.value, dep_id),
                    project_id=project_id,
                    source_entity_id=module_id,
                    relation_type=RelationType.DEPENDS_ON,
                    target_entity_id=dep_id,
                    confidence=0.85,
                )
            )

        function_names = set()
        for match in list(FUNCTION_RE.finditer(source)) + list(ARROW_RE.finditer(source)):
            name = match.group(1)
            if name in function_names:
                continue
            function_names.add(name)
            entity = self._function_entity(project_id, rel_path, source, match)
            entities.append(entity)
            relationships.append(self._contains(project_id, module_id, entity.id))

        for match in CLASS_RE.finditer(source):
            entity = self._class_entity(project_id, rel_path, source, match)
            entities.append(entity)
            relationships.append(self._contains(project_id, module_id, entity.id))

        for match in ROUTE_RE.finditer(source):
            method, path = match.group(1).upper(), match.group(2)
            line = self._line_for_match(source, match.start())
            route_name = f"{method} {path}"
            route = Entity(
                id=stable_id("ent", project_id, EntityType.API_ROUTE.value, route_name, rel_path, line),
                project_id=project_id,
                type=EntityType.API_ROUTE,
                name=route_name,
                file_path=rel_path,
                start_line=line,
                end_line=line,
                summary=f"API route {route_name} is declared in {rel_path}.",
                metadata={"method": method, "path": path, "framework_hint": "Express or compatible router"},
                updated_at=utc_now(),
            )
            entities.append(route)
            relationships.append(self._contains(project_id, module_id, route.id))

        documents.append(
            Document(
                id=stable_id("doc", project_id, "file", rel_path),
                project_id=project_id,
                kind="file",
                ref_id=module_id,
                title=rel_path,
                body=self._file_summary(rel_path, entities),
                file_path=rel_path,
                metadata={"language": "typescript"},
            )
        )
        for entity in entities:
            if entity.type != EntityType.DEPENDENCY:
                documents.append(
                    Document(
                        id=stable_id("doc", project_id, "entity", entity.id),
                        project_id=project_id,
                        kind="entity",
                        ref_id=entity.id,
                        title=entity.name,
                        body=f"{entity.type.value} {entity.name}. {entity.summary}",
                        file_path=entity.file_path,
                        metadata={"entity_type": entity.type.value},
                    )
                )

        return ParseOutput(entities=entities, relationships=relationships, documents=documents)

    def _function_entity(self, project_id: str, rel_path: str, source: str, match: re.Match[str]) -> Entity:
        line = self._line_for_match(source, match.start())
        args = [arg.strip() for arg in match.group(2).split(",") if arg.strip()]
        name = match.group(1)
        return Entity(
            id=stable_id("ent", project_id, EntityType.FUNCTION.value, name, rel_path, line),
            project_id=project_id,
            type=EntityType.FUNCTION,
            name=name,
            file_path=rel_path,
            start_line=line,
            end_line=line,
            summary=f"Function {name} accepts {', '.join(args) if args else 'no explicit arguments'}.",
            metadata={"args": args, "language": "typescript"},
            updated_at=utc_now(),
        )

    def _class_entity(self, project_id: str, rel_path: str, source: str, match: re.Match[str]) -> Entity:
        line = self._line_for_match(source, match.start())
        name = match.group(1)
        base = match.group(2)
        return Entity(
            id=stable_id("ent", project_id, EntityType.CLASS.value, name, rel_path, line),
            project_id=project_id,
            type=EntityType.CLASS,
            name=name,
            file_path=rel_path,
            start_line=line,
            end_line=line,
            summary=f"Class {name}{f' extends {base}' if base else ''}.",
            metadata={"base": base, "language": "typescript"},
            updated_at=utc_now(),
        )

    def _contains(self, project_id: str, module_id: str, entity_id: str) -> Relationship:
        return Relationship(
            id=stable_id("rel", project_id, module_id, RelationType.CONTAINS.value, entity_id),
            project_id=project_id,
            source_entity_id=module_id,
            relation_type=RelationType.CONTAINS,
            target_entity_id=entity_id,
            confidence=1.0,
        )

    def _file_summary(self, rel_path: str, entities: list[Entity]) -> str:
        named = [f"{entity.type.value}:{entity.name}" for entity in entities if entity.file_path == rel_path]
        return f"File {rel_path} contains {', '.join(named[:20]) if named else 'module code'}."

    def _top_level_package(self, imported: str) -> str:
        if imported.startswith("@"):
            return "/".join(imported.split("/")[:2])
        return imported.split("/")[0]

    def _line_for_match(self, source: str, index: int) -> int:
        return source.count("\n", 0, index) + 1
