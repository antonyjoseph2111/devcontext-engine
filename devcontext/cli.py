from __future__ import annotations

import argparse
import json

from devcontext.api.dependencies import get_ingestion_engine, get_retrieval_engine, get_store
from devcontext.core.models import DecisionCreate, IngestRequest, ProjectCreate
from devcontext.core.onboarding import OnboardingBuilder
from devcontext.watcher.file_watcher import PollingWatcher


def main() -> None:
    parser = argparse.ArgumentParser(prog="devcontext", description="Persistent AI memory for coding projects.")
    sub = parser.add_subparsers(dest="command", required=True)

    create = sub.add_parser("create", help="Create a project memory root.")
    create.add_argument("name")
    create.add_argument("root_path")

    sub.add_parser("projects", help="List projects.")

    ingest = sub.add_parser("ingest", help="Ingest a project.")
    ingest.add_argument("project_id")
    ingest.add_argument("--root-path")
    ingest.add_argument("--force", action="store_true")

    decision = sub.add_parser("decision", help="Log an architecture decision.")
    decision.add_argument("project_id")
    decision.add_argument("title")
    decision.add_argument("reason")
    decision.add_argument("--alternative", action="append", default=[])
    decision.add_argument("--related", action="append", default=[])

    query = sub.add_parser("query", help="Build a context pack for a request.")
    query.add_argument("project_id")
    query.add_argument("query")
    query.add_argument("--max-items", type=int, default=12)

    watch = sub.add_parser("watch", help="Continuously update memory with a polling watcher.")
    watch.add_argument("project_id")
    watch.add_argument("--interval", type=float, default=3.0)

    onboarding = sub.add_parser("onboarding", help="Generate a new-developer onboarding brief.")
    onboarding.add_argument("project_id")

    args = parser.parse_args()
    store = get_store()

    if args.command == "create":
        print_json(store.create_project(ProjectCreate(name=args.name, root_path=args.root_path)))
    elif args.command == "projects":
        print_json(store.list_projects())
    elif args.command == "ingest":
        project = store.get_project(args.project_id)
        if not project:
            raise SystemExit("Project not found")
        payload = IngestRequest(root_path=args.root_path, force=args.force)
        print_json(get_ingestion_engine().ingest_project(project, payload.root_path, payload.force))
    elif args.command == "decision":
        payload = DecisionCreate(
            title=args.title,
            reason=args.reason,
            alternatives=args.alternative,
            related_entities=args.related,
        )
        print_json(store.add_decision(args.project_id, payload))
    elif args.command == "query":
        print_json(get_retrieval_engine().build_context_pack(args.project_id, args.query, args.max_items))
    elif args.command == "watch":
        project = store.get_project(args.project_id)
        if not project:
            raise SystemExit("Project not found")
        PollingWatcher(get_ingestion_engine(), project, args.interval).run_forever()
    elif args.command == "onboarding":
        print(OnboardingBuilder(store).build_markdown(args.project_id))


def print_json(value) -> None:
    if hasattr(value, "model_dump"):
        value = value.model_dump()
    elif isinstance(value, list):
        value = [item.model_dump() if hasattr(item, "model_dump") else item for item in value]
    print(json.dumps(value, indent=2))


if __name__ == "__main__":
    main()
