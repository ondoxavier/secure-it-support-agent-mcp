"""Recherche par mots-clés dans la documentation technique (data/kb/*.md).

Volontairement simple et sans dépendance : normalisation (minuscules, sans accents),
suppression des mots vides, pondération TF-IDF par section. Une recherche sémantique
(embeddings) est une amélioration possible, sans changer le contrat de l'outil.
"""

import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from src.config import PROJECT_ROOT
from src.mcp_server.models import DocHit

KB_DIR = PROJECT_ROOT / "data" / "kb"
EXCERPT_MAX_CHARS = 600
TITLE_WEIGHT = 2.0

_STOPWORDS = frozenset(
    """a au aux avec ce ces comment dans de des du elle en est et il je la le les leur ma mais
    me mes mon ne nous on ou par pas pour qu que quel quelle quels quelles qui sa se ses son
    sur ta te tes ton tu un une vos votre vous y faire fait dois doit peux peut quoi suis
    sont ai as avez the is to of and""".split()
)


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in text if not unicodedata.combining(c))


def tokenize(text: str) -> list[str]:
    tokens = []
    for word in re.findall(r"[a-z0-9]+", normalize(text)):
        if len(word) < 2 or word in _STOPWORDS:
            continue
        if len(word) > 3 and word[-1] in "sx":  # pluriel très simplifié : « imprimantes » -> « imprimante »
            word = word[:-1]
        tokens.append(word)
    return tokens


@dataclass(frozen=True)
class Section:
    doc_id: str
    doc_title: str
    heading: str
    text: str
    terms: Counter
    title_terms: frozenset


def _parse(path: Path) -> list[Section]:
    content = path.read_text(encoding="utf-8")
    lines = content.splitlines()
    doc_title = lines[0].lstrip("# ").strip() if lines and lines[0].startswith("# ") else path.stem
    sections, heading, buffer = [], "Introduction", []

    def flush():
        text = "\n".join(buffer).strip()
        if text:
            sections.append(Section(
                doc_id=path.stem, doc_title=doc_title, heading=heading, text=text,
                terms=Counter(tokenize(f"{heading} {text}")),
                title_terms=frozenset(tokenize(f"{doc_title} {heading}")),
            ))

    for line in lines[1:]:
        if line.startswith("## "):
            flush()
            heading, buffer = line[3:].strip(), []
        else:
            buffer.append(line)
    flush()
    return sections


@lru_cache(maxsize=1)
def load_sections(kb_dir: Path = KB_DIR) -> tuple[Section, ...]:
    return tuple(s for path in sorted(kb_dir.glob("*.md")) for s in _parse(path))


def search(query: str, top_k: int = 3, kb_dir: Path = KB_DIR) -> list[DocHit]:
    """Renvoie au plus top_k documents distincts, chacun avec sa section la plus pertinente."""
    sections = load_sections(kb_dir)
    query_terms = set(tokenize(query))
    if not sections or not query_terms:
        return []

    n = len(sections)
    doc_freq = {t: sum(1 for s in sections if t in s.terms) for t in query_terms}

    best_by_doc: dict[str, tuple[float, Section]] = {}
    for section in sections:
        score = 0.0
        for term in query_terms:
            tf = section.terms.get(term, 0)
            if not tf:
                continue
            idf = math.log(1 + n / doc_freq[term])
            score += (1 + math.log(tf)) * idf * (TITLE_WEIGHT if term in section.title_terms else 1.0)
        if score > 0 and score > best_by_doc.get(section.doc_id, (0.0, None))[0]:
            best_by_doc[section.doc_id] = (score, section)

    ranked = sorted(best_by_doc.values(), key=lambda item: item[0], reverse=True)[:top_k]
    return [
        DocHit(
            doc_id=s.doc_id,
            title=s.doc_title,
            section=s.heading,
            excerpt=s.text[:EXCERPT_MAX_CHARS],
            score=round(score, 2),
        )
        for score, s in ranked
    ]
