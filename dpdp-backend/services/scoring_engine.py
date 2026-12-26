"""Approximate semantic policy alignment against a small, versioned checklist."""
import json
import re
from functools import lru_cache
from pathlib import Path
from threading import Lock

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from core.config import settings

CHECKLIST = Path(__file__).resolve().parents[2] / "data" / "dpdp_clauses.json"
if not CHECKLIST.exists():
    CHECKLIST = Path(__file__).resolve().parents[1] / "data" / "dpdp_clauses.json"
_model_lock = Lock()
_plot_lock = Lock()
DISCLAIMER = ("Automated policy-text alignment against a limited sample checklist; "
              "not a legal compliance determination or evidence of actual operational controls. Applicability, exemptions, negation, implementation and commencement must be reviewed manually.")


@lru_cache(maxsize=1)
def get_model():
    from services.semantic_model import MiniLM
    return MiniLM()


CHECKLIST_VERSION = "2026-12-26.2"


def load_clauses():
    return json.loads(CHECKLIST.read_text(encoding="utf-8"))


def analyze_compliance(policy_text: str, graph_file=None):
    clauses = load_clauses()
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", policy_text) if len(s.strip()) > 20]
    # Keep bounded chunks; no silent truncation of the entire upload.
    chunks = []
    for sentence in sentences:
        words = sentence.split()
        chunks.extend(" ".join(words[i:i+100]) for i in range(0, len(words), 100))
    if not chunks:
        raise ValueError("No sufficiently detailed policy text was found.")
    if len(chunks) > 2000:
        raise ValueError("Policy has too many text segments for a single analysis.")
    with _model_lock:
        model = get_model()
        policy_embeddings = model.encode(chunks)
        clause_embeddings = model.encode([c["description"] for c in clauses])
    def normalize(vectors):
        vectors = np.asarray(vectors, dtype=np.float32)
        return vectors / np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-12)
    sims = normalize(clause_embeddings) @ normalize(policy_embeddings).T
    sections, missing, explanations, scores = {}, [], [], []
    for clause, row in zip(clauses, sims):
        index = int(np.argmax(row))
        score = round(float(np.clip(row[index], 0, 1) * 100), 2)
        matched = score >= settings.SIMILARITY_THRESHOLD
        name = clause["title"]
        contextual = clause.get("contextual", False)
        if not contextual:
            scores.append(score)
        details = {
            "section": clause["section"], "category": clause["category"],
            "similarity_score": score, "status": "Review applicability" if contextual else ("Candidate" if matched else "No strong match"),
            "contextual": contextual,
        }
        sections[name] = details
        explanations.append({
            "clause_title": name, **details,
            "policy_sentence": chunks[index][:600],
            "review_note": ("Conditional obligation; confirm applicability and evidence independently." if contextual else
                            ("Semantic match candidate; verify manually, including negation." if matched else "No strong text match; investigate.")),
        })
        if not matched and not contextual:
            missing.append(name)
    overall = round(sum(scores) / len(scores), 2)
    risk = "Low Risk" if overall >= 75 else "Medium Risk" if overall >= 45 else "High Risk"
    recommendations = [f"Manually review policy coverage of {clause}." for clause in missing]
    if not recommendations:
        recommendations = ["Review matched excerpts and underlying controls before drawing conclusions."]
    graph = ""
    if graph_file is not None:
        with _plot_lock:
            fig, ax = plt.subplots(figsize=(10, 8))
            ax.barh(list(sections), [x["similarity_score"] for x in sections.values()],
                    color=["#94a3b8" if x["contextual"] else "#2563eb" for x in sections.values()])
            ax.axvline(settings.SIMILARITY_THRESHOLD, color="darkorange", linestyle="--", label="Review threshold")
            ax.set_xlim(0, 100)
            ax.set_xlabel("Semantic similarity (%) · gray = contextual review")
            ax.set_title("DPDP checklist – policy text match candidates")
            ax.invert_yaxis()
            ax.legend()
            fig.tight_layout()
            fig.savefig(graph_file)
            plt.close(fig)
        graph = str(graph_file)
    return {"overall_score": overall, "risk_level": risk, "section_analysis": sections,
            "missing_clauses": missing, "recommendations": recommendations,
            "graph_path": graph, "explanations": explanations,
            "matched_count": len(scores)-len(missing), "checklist_count": len(clauses),
            "scored_count": len(scores), "checklist_version": CHECKLIST_VERSION,
            "score_method": "Mean clipped cosine similarity × 100 across general review topics; contextual topics excluded; heuristic only",
            "disclaimer": DISCLAIMER}
