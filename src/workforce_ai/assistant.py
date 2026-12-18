"""HR policy assistant: answers questions from the policy library, with citations.

Pipeline for every question:

1. redact common personal identifiers (emails, phone and ID numbers);
2. screen for people-decision requests (hiring, firing, ranking) and refuse them;
3. flag personal or sensitive matters (harassment, health, grievances) for a human;
4. retrieve the best-matching policy sections with BM25;
5. answer *only* from those sections - by quoting them (default, offline) or,
   if an Anthropic client is supplied, by asking Claude to write a short answer
   grounded in the quoted sections with citations;
6. if nothing relevant is found, say so and point to HR rather than guessing.
"""

from __future__ import annotations

import math
import os
import re
from collections import Counter
from dataclasses import dataclass, field
from importlib import resources
from typing import Any

from .guardrails import screen_request
from .oversight import AuditLog
from .privacy import redact_pii

DEFAULT_MODEL = "claude-opus-5-5"
MIN_SCORE = 1.5
MIN_COVERAGE = 0.55  # share of the question's (IDF-weighted) terms that the best section must contain
SECOND_HIT_RATIO = 0.6
_SYNONYMS: dict[str, tuple[str, ...]] = {
    "job": ("role",),
    "replace": ("automation", "headcount"),
    "lose": ("headcount", "redeployment"),
    "fire": ("termination",),
    "salary": ("pay",),
    "wfh": ("remote",),
    "home": ("remote",),
    "holiday": ("leave",),
    "vacation": ("leave",),
    "chatgpt": ("public", "consumer", "ai", "tool"),
    "redundancy": ("headcount", "termination"),
}
SENSITIVE_EXPANSION = "grievance concern confidential speak-up line harassment discrimination"

_STOP = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "can",
        "do",
        "does",
        "for",
        "from",
        "how",
        "i",
        "if",
        "in",
        "is",
        "it",
        "its",
        "me",
        "my",
        "of",
        "on",
        "or",
        "our",
        "so",
        "that",
        "the",
        "this",
        "to",
        "we",
        "what",
        "when",
        "where",
        "which",
        "who",
        "will",
        "with",
        "you",
        "your",
        "am",
        "have",
        "has",
        "any",
        "should",
        "would",
        "could",
        "many",
        "much",
        "get",
        "long",
        "need",
        "tell",
        "about",
        "there",
        "please",
        "know",
    ]
)

_SENSITIVE = re.compile(
    r"\b(harass\w*|bull(y|ied|ying)|discriminat\w*|assault\w*|unsafe|whistle\w*|retaliat\w*|"
    r"mental health|depress\w*|anxiety|pregnan\w*|disabilit\w*|my manager is|i am being|i'm being)\b",
    re.IGNORECASE,
)


def _tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    out = []
    for w in words:
        if w in _STOP:
            continue
        for suffix in ("ment", "ing", "ed", "es", "s"):
            if len(w) > 4 and w.endswith(suffix):
                w = w[: -len(suffix)]
                break
        out.append(w)
    return out


@dataclass(frozen=True)
class Section:
    doc: str
    title: str
    heading: str
    text: str

    @property
    def citation(self) -> str:
        return f"{self.title} > {self.heading}"


def load_sections() -> list[Section]:
    sections: list[Section] = []
    root = resources.files("workforce_ai") / "policies"
    for entry in sorted(root.iterdir(), key=lambda p: p.name):
        if not entry.name.endswith(".md"):
            continue
        raw = entry.read_text(encoding="utf-8")
        title_match = re.search(r"^# (.+)$", raw, re.MULTILINE)
        title = title_match.group(1).strip() if title_match else entry.name
        for block in re.split(r"^## ", raw, flags=re.MULTILINE)[1:]:
            heading, _, body = block.partition("\n")
            sections.append(Section(entry.name, title, heading.strip(), " ".join(body.split())))
    return sections


class BM25:
    def __init__(self, docs: list[list[str]], k1: float = 1.4, b: float = 0.75) -> None:
        self.docs = docs
        self.k1, self.b = k1, b
        self.avgdl = sum(len(d) for d in docs) / max(1, len(docs))
        df: Counter[str] = Counter()
        for d in docs:
            df.update(set(d))
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}
        self.tf = [Counter(d) for d in docs]

    def coverage(self, query: list[str], doc_index: int) -> float:
        """IDF-weighted share of query terms present in a document (unknown terms count at maximum IDF).

        A term also counts as present when one of its listed synonyms is.
        """
        max_idf = max(self.idf.values(), default=1.0)
        weights = {t: self.idf.get(t, max_idf) for t in set(query)}
        total = sum(weights.values())
        tf = self.tf[doc_index]
        present = sum(w for t, w in weights.items() if t in tf or any(syn in tf for syn in _tokens(" ".join(_SYNONYMS.get(t, ())))))
        return present / total if total else 0.0

    def scores(self, query: list[str]) -> list[float]:
        out = []
        for tf, doc in zip(self.tf, self.docs, strict=True):
            s = 0.0
            for t in query:
                if t not in tf:
                    continue
                f = tf[t]
                s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * len(doc) / self.avgdl))
            out.append(s)
        return out


@dataclass
class Answer:
    text: str
    mode: str  # "extractive", "llm", "refused", "not_found"
    citations: list[str] = field(default_factory=list)
    escalate_to_hr: bool = False
    redacted: list[str] = field(default_factory=list)


SYSTEM_PROMPT = (
    "You answer employees' questions about Example Corp's HR policies. Use only the policy excerpts "
    "provided in the user message. Cite each excerpt you rely on by its label in square brackets, "
    "for example [Leave and Flexible Work > Notice periods]. If the excerpts do not answer the question, "
    "say that the policy library does not cover it and suggest contacting HR. Do not give legal advice, "
    "do not speculate about any individual's case, and never recommend hiring, firing, ranking, promotion, "
    "pay or disciplinary decisions about people. Keep answers under 120 words."
)


class PolicyAssistant:
    def __init__(self, client: Any | None = None, model: str | None = None, audit: AuditLog | None = None) -> None:
        self.sections = load_sections()
        self.index = BM25([_tokens(s.heading + " " + s.title + " " + s.text) for s in self.sections])
        self.client = client
        self.model = model or os.environ.get("WFAI_LLM_MODEL", DEFAULT_MODEL)
        self.audit = audit

    def retrieve(self, question: str, k: int = 2, expand: str = "") -> list[tuple[float, Section]]:
        query = _tokens(question)
        if not query:
            return []
        synonyms = [syn for t in query for syn in _tokens(" ".join(_SYNONYMS.get(t, ())))]
        scores = self.index.scores(query + synonyms + _tokens(expand))
        ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:3]
        # keep strong matches that also contain most of what was asked about
        qualified = [i for i in ranked if scores[i] >= MIN_SCORE and self.index.coverage(query, i) >= MIN_COVERAGE]
        if not qualified:
            return []
        best = scores[qualified[0]]
        keep = [i for i in qualified if scores[i] >= SECOND_HIT_RATIO * best]
        return [(round(scores[i], 3), self.sections[i]) for i in keep][:k]

    def ask(self, question: str) -> Answer:
        clean, redacted = redact_pii(question)
        screen = screen_request(clean)
        if not screen.allowed:
            answer = Answer(screen.message, "refused", redacted=redacted)
            self._log(clean, answer)
            return answer

        escalate = bool(_SENSITIVE.search(clean))
        hits = self.retrieve(clean, expand=SENSITIVE_EXPANSION if escalate else "")
        if not hits:
            answer = Answer(
                "I couldn't find this in the policy library, so I won't guess. Please contact your HR Business Partner.",
                "not_found",
                escalate_to_hr=True,
                redacted=redacted,
            )
            self._log(clean, answer)
            return answer

        citations = [sec.citation for _, sec in hits]
        if self.client is not None:
            text = self._llm_answer(self.client, clean, [sec for _, sec in hits])
            mode = "llm" if text else "extractive"
        else:
            text, mode = None, "extractive"
        if not text:
            text = "\n\n".join(f"[{sec.citation}] {sec.text}" for _, sec in hits)
        if escalate:
            text += (
                "\n\nThis sounds like it may be about a personal or sensitive situation. "
                "You can talk to your HR Business Partner or the confidential speak-up line; a person will handle it."
            )
        answer = Answer(text, mode, citations, escalate, redacted)
        self._log(clean, answer)
        return answer

    def _llm_answer(self, client: Any, question: str, sections: list[Section]) -> str | None:
        excerpts = "\n\n".join(f'<excerpt label="{s.citation}">\n{s.text}\n</excerpt>' for s in sections)
        response = client.beta.messages.create(
            model=self.model,
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            output_config={"effort": "low"},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            messages=[{"role": "user", "content": f"{excerpts}\n\nQuestion: {question}"}],
        )
        if getattr(response, "stop_reason", None) == "refusal":
            return None
        parts = [b.text for b in response.content if getattr(b, "type", None) == "text"]
        text = "".join(parts).strip()
        return text or None

    def _log(self, question: str, answer: Answer) -> None:
        if self.audit is not None:
            self.audit.append(
                "policy_assistant",
                f"answer:{answer.mode}",
                "policy_question",
                {"question_redacted": question, "citations": answer.citations, "escalated": answer.escalate_to_hr},
            )


def anthropic_client_from_env() -> Any | None:
    """Return an Anthropic client if the optional SDK is installed and credentials are configured."""
    if not (os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")):
        return None
    try:
        import anthropic
    except ImportError:
        return None
    return anthropic.Anthropic()
