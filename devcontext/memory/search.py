from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

from devcontext.core.models import Document
from devcontext.memory.sqlite_store import SQLiteStore


TOKEN_RE = re.compile(r"[a-zA-Z][a-zA-Z0-9_]{1,}")

SYNONYMS = {
    "auth": ["authentication", "authorize", "jwt", "token", "login", "oauth", "session", "refresh"],
    "authentication": ["auth", "jwt", "token", "login", "oauth", "session"],
    "jwt": ["token", "access", "refresh", "auth"],
    "database": ["db", "model", "schema", "migration", "sql", "orm"],
    "api": ["route", "endpoint", "controller", "handler", "request", "response"],
    "test": ["tests", "pytest", "unittest", "spec", "coverage"],
    "frontend": ["ui", "component", "react", "vue", "page", "css"],
    "config": ["settings", "environment", "env", "secret"],
}


@dataclass(frozen=True)
class SearchHit:
    document: Document
    score: float
    reason: str


class LocalSearchIndex:
    def __init__(self, store: SQLiteStore):
        self.store = store

    def search(self, project_id: str, query: str, limit: int = 12) -> list[SearchHit]:
        documents = self.store.get_documents(project_id)
        if not documents:
            return []

        query_terms = expand_terms(tokenize(query))
        if not query_terms:
            return []

        doc_terms = [Counter(tokenize(f"{doc.title} {doc.body}")) for doc in documents]
        doc_freq = Counter()
        for terms in doc_terms:
            for term in terms:
                doc_freq[term] += 1

        hits: list[SearchHit] = []
        total_docs = len(documents)
        for doc, terms in zip(documents, doc_terms, strict=True):
            lexical = 0.0
            matched: list[str] = []
            for term, weight in query_terms.items():
                if term not in terms:
                    continue
                idf = math.log((1 + total_docs) / (1 + doc_freq[term])) + 1.0
                lexical += weight * (1 + math.log(terms[term])) * idf
                matched.append(term)

            title_bonus = 0.0
            title_tokens = set(tokenize(doc.title))
            for term in query_terms:
                if term in title_tokens:
                    title_bonus += 1.5

            kind_bonus = 0.7 if doc.kind in {"decision", "entity"} else 0.2
            score = lexical + title_bonus + kind_bonus
            if score > 0:
                reason = "matched " + ", ".join(matched[:6])
                hits.append(SearchHit(document=doc, score=round(score, 4), reason=reason))

        hits.sort(key=lambda hit: hit.score, reverse=True)
        return hits[:limit]


def tokenize(text: str) -> list[str]:
    return [token.lower() for token in TOKEN_RE.findall(split_camel(text))]


def split_camel(text: str) -> str:
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    return text.replace("_", " ").replace("-", " ")


def expand_terms(tokens: list[str]) -> dict[str, float]:
    terms: dict[str, float] = {}
    for token in tokens:
        terms[token] = max(terms.get(token, 0.0), 1.0)
        for synonym in SYNONYMS.get(token, []):
            terms[synonym] = max(terms.get(synonym, 0.0), 0.55)
    return terms
