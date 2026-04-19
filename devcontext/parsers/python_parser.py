from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

from devcontext.core.models import Document, Entity, EntityType, ParseOutput, RelationType, Relationship, utc_now
from devcontext.memory.ids import stable_id
from devcontext.parsers.base import CodeParser


class PythonParser(CodeParser):
    extensions = {".py"}

    def parse(self, project_id: str, root_path: Path, file_path: Path, source: str) -> ParseOutput:
        rel_path = file_path.relative_to(root_path).as_posix()
        module_name = rel_path.removesuffix(".py").replace("/", ".")
        module_id = stable_id("ent", project_id, EntityType.MODULE.value, module_name, rel_path)
        module = Entity(
            id=module_id,
            project_id=project_id,
            type=EntityType.MODULE,
            name=module_name,
            file_path=rel_path,
            start_line=1,
            end_line=max(1, len(source.splitlines())),
            summary=f"Python module {module_name}.",
            metadata={"language": "python"},
            updated_at=utc_now(),
        )

        try:
            tree = ast.parse(source)
        except SyntaxError as exc:
            document = Document(
                id=stable_id("doc", project_id, "file", rel_path),
                project_id=project_id,
                kind="file",
                ref_id=module_id,
                title=rel_path,
                body=f"Python file with a syntax error near line {exc.lineno}: {exc.msg}",
                file_path=rel_path,
                metadata={"language": "python", "parse_error": exc.msg},
            )
            return ParseOutput(entities=[module], documents=[document])

        entities = [module]
        relationships: list[Relationship] = []
        documents: list[Document] = []

        imports = self._imports(tree)
        for imported in imports:
            dep_id = stable_id("ent", project_id, EntityType.DEPENDENCY.value, imported)
            dependency = Entity(
                id=dep_id,
                project_id=project_id,
                type=EntityType.DEPENDENCY,
                name=imported,
                summary=f"Imported Python dependency {imported}.",
                metadata={"language": "python"},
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
                    confidence=0.9,
                )
            )

        top_level_defs = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
        for node in top_level_defs:
            if isinstance(node, ast.ClassDef):
                entity = self._class_entity(project_id, rel_path, node)
            else:
                entity = self._function_entity(project_id, rel_path, node)
            entities.append(entity)
            relationships.append(
                Relationship(
                    id=stable_id("rel", project_id, module_id, RelationType.CONTAINS.value, entity.id),
                    project_id=project_id,
                    source_entity_id=module_id,
                    relation_type=RelationType.CONTAINS,
                    target_entity_id=entity.id,
                    confidence=1.0,
                )
            )

            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                route = self._route_entity(project_id, rel_path, node, entity.id)
                if route:
                    route_entity, route_relationship = route
                    entities.append(route_entity)
                    relationships.append(route_relationship)

        feature_entities = self._infer_features(project_id, rel_path, module_name, source)
        for feature in feature_entities:
            entities.append(feature)
            relationships.append(
                Relationship(
                    id=stable_id("rel", project_id, feature.id, RelationType.IMPLEMENTED_IN.value, module_id),
                    project_id=project_id,
                    source_entity_id=feature.id,
                    relation_type=RelationType.IMPLEMENTED_IN,
                    target_entity_id=module_id,
                    confidence=0.65,
                )
            )

        documents.append(
            Document(
                id=stable_id("doc", project_id, "file", rel_path),
                project_id=project_id,
                kind="file",
                ref_id=module_id,
                title=rel_path,
                body=self._file_summary(rel_path, entities, imports),
                file_path=rel_path,
                metadata={"language": "python"},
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

    def _imports(self, tree: ast.Module) -> list[str]:
        imports: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.extend(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.append(node.module.split(".")[0])
        return sorted(set(imports))

    def _class_entity(self, project_id: str, rel_path: str, node: ast.ClassDef) -> Entity:
        bases = [self._name(base) for base in node.bases]
        entity_type = EntityType.DATABASE_MODEL if any(base in {"Base", "Model", "SQLModel"} for base in bases) else EntityType.CLASS
        methods = [item.name for item in node.body if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))]
        summary = f"Class {node.name}"
        if bases:
            summary += f" extends {', '.join(bases)}"
        if methods:
            summary += f" and defines methods {', '.join(methods[:6])}"
        summary += "."
        return Entity(
            id=stable_id("ent", project_id, entity_type.value, node.name, rel_path, node.lineno),
            project_id=project_id,
            type=entity_type,
            name=node.name,
            file_path=rel_path,
            start_line=node.lineno,
            end_line=getattr(node, "end_lineno", node.lineno),
            summary=summary,
            metadata={"bases": bases, "methods": methods, "language": "python"},
            updated_at=utc_now(),
        )

    def _function_entity(self, project_id: str, rel_path: str, node: ast.FunctionDef | ast.AsyncFunctionDef) -> Entity:
        args = [arg.arg for arg in node.args.args]
        calls = sorted({self._name(call.func) for call in ast.walk(node) if isinstance(call, ast.Call) and self._name(call.func)})
        return Entity(
            id=stable_id("ent", project_id, EntityType.FUNCTION.value, node.name, rel_path, node.lineno),
            project_id=project_id,
            type=EntityType.FUNCTION,
            name=node.name,
            file_path=rel_path,
            start_line=node.lineno,
            end_line=getattr(node, "end_lineno", node.lineno),
            summary=f"Function {node.name} accepts {', '.join(args) if args else 'no explicit arguments'}.",
            metadata={"args": args, "calls": calls[:20], "async": isinstance(node, ast.AsyncFunctionDef), "language": "python"},
            updated_at=utc_now(),
        )

    def _route_entity(
        self,
        project_id: str,
        rel_path: str,
        node: ast.FunctionDef | ast.AsyncFunctionDef,
        handler_id: str,
    ) -> tuple[Entity, Relationship] | None:
        for decorator in node.decorator_list:
            route = self._route_from_decorator(decorator)
            if not route:
                continue
            method, path = route
            route_name = f"{method.upper()} {path}"
            route_id = stable_id("ent", project_id, EntityType.API_ROUTE.value, route_name, rel_path, node.lineno)
            route_entity = Entity(
                id=route_id,
                project_id=project_id,
                type=EntityType.API_ROUTE,
                name=route_name,
                file_path=rel_path,
                start_line=node.lineno,
                end_line=getattr(node, "end_lineno", node.lineno),
                summary=f"API route {route_name} is handled by {node.name}.",
                metadata={"method": method.upper(), "path": path, "handler": node.name, "framework_hint": "FastAPI"},
                updated_at=utc_now(),
            )
            relationship = Relationship(
                id=stable_id("rel", project_id, route_id, RelationType.IMPLEMENTED_BY.value, handler_id),
                project_id=project_id,
                source_entity_id=route_id,
                relation_type=RelationType.IMPLEMENTED_BY,
                target_entity_id=handler_id,
                confidence=0.95,
            )
            return route_entity, relationship
        return None

    def _route_from_decorator(self, decorator: ast.AST) -> tuple[str, str] | None:
        if not isinstance(decorator, ast.Call):
            return None
        name = self._name(decorator.func)
        method = name.split(".")[-1].lower() if name else ""
        if method not in {"get", "post", "put", "patch", "delete", "options", "head"}:
            return None
        if not decorator.args or not isinstance(decorator.args[0], ast.Constant) or not isinstance(decorator.args[0].value, str):
            return None
        return method, decorator.args[0].value

    def _infer_features(self, project_id: str, rel_path: str, module_name: str, source: str) -> list[Entity]:
        hints = {
            "auth": "Auth System",
            "jwt": "Auth System",
            "oauth": "Auth System",
            "login": "Auth System",
            "user": "User Management",
            "payment": "Payments",
            "billing": "Billing",
            "email": "Email Delivery",
            "test": "Test Suite",
        }
        haystack = f"{module_name} {rel_path} {source[:4000]}".lower()
        features = sorted({label for needle, label in hints.items() if needle in haystack})
        return [
            Entity(
                id=stable_id("ent", project_id, EntityType.FEATURE.value, feature),
                project_id=project_id,
                type=EntityType.FEATURE,
                name=feature,
                summary=f"Feature inferred from code references in {rel_path}.",
                metadata={"source": "heuristic", "evidence_file": rel_path},
                updated_at=utc_now(),
            )
            for feature in features
        ]

    def _file_summary(self, rel_path: str, entities: list[Entity], imports: list[str]) -> str:
        named = [f"{entity.type.value}:{entity.name}" for entity in entities if entity.file_path == rel_path]
        pieces = [f"File {rel_path} contains {', '.join(named[:20]) if named else 'module code'}."]
        if imports:
            pieces.append(f"Imports {', '.join(imports[:20])}.")
        return " ".join(pieces)

    def _name(self, node: Any) -> str:
        if isinstance(node, ast.Name):
            return node.id
        if isinstance(node, ast.Attribute):
            parent = self._name(node.value)
            return f"{parent}.{node.attr}" if parent else node.attr
        if isinstance(node, ast.Call):
            return self._name(node.func)
        if isinstance(node, ast.Subscript):
            return self._name(node.value)
        return ""
