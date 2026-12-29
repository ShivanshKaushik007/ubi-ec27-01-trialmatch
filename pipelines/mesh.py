"""Offline-first MeSH (Medical Subject Headings) mapping and query expansion (FR-S01).

Primary source:
- Authoritative NLM MeSH annotations already present in ClinicalTrials.gov API v2
  study payloads under `derivedSection.conditionBrowseModule` (`meshes` & `ancestors`).

Fallback & query expansion:
- Pure-stdlib curated taxonomy covering TrialMatch's core therapeutic areas, common
  clinical abbreviations/synonyms (e.g., T2DM, HTN, TNBC, high blood pressure), and
  parent MeSH hierarchy categories (e.g., Respiratory Tract Diseases, Metabolic Diseases).

Keeping this module inside `pipelines/` with zero third-party dependencies allows both
the pipeline runner container (`pipelines/Dockerfile`) and the FastAPI backend container
(`backend/Dockerfile`) to import `from pipelines.mesh import ...` identically.
"""

from __future__ import annotations

import re
from typing import Any

MESH_ID_PATTERN = re.compile(r"^[DC]\d{6,7}$")

# Curated MeSH descriptor entries.
# IDs follow NLM Medical Subject Headings (https://meshb.nlm.nih.gov/).
MESH_DESCRIPTORS: list[dict[str, Any]] = [
    {
        "id": "D001249",
        "term": "Asthma",
        "tree_numbers": ["C08.127.108", "C08.381.495.108", "C08.674.095", "C20.543.480.680.095"],
        "synonyms": [
            "asthma",
            "bronchial asthma",
            "eosinophilic asthma",
            "severe asthma",
            "allergic asthma",
            "uncontrolled asthma",
            "reactive airway disease",
            "asthmatic",
        ],
        "ancestors": [
            {"id": "D001982", "term": "Bronchial Diseases"},
            {"id": "D012140", "term": "Respiratory Tract Diseases"},
            {"id": "D006967", "term": "Hypersensitivity"},
            {"id": "D007154", "term": "Immune System Diseases"},
        ],
    },
    {
        "id": "D001250",
        "term": "Status Asthmaticus",
        "tree_numbers": ["C08.127.108.500", "C08.674.095.500"],
        "synonyms": ["status asthmaticus", "acute severe asthma"],
        "ancestors": [
            {"id": "D001249", "term": "Asthma"},
            {"id": "D001982", "term": "Bronchial Diseases"},
            {"id": "D012140", "term": "Respiratory Tract Diseases"},
        ],
    },
    {
        "id": "D056603",
        "term": "Asthma, Aspirin-Induced",
        "tree_numbers": ["C08.127.108.110", "C20.543.480.680.095.110"],
        "synonyms": ["aspirin-induced asthma", "aerd", "aspirin exacerbated respiratory disease"],
        "ancestors": [
            {"id": "D001249", "term": "Asthma"},
            {"id": "D001982", "term": "Bronchial Diseases"},
            {"id": "D012140", "term": "Respiratory Tract Diseases"},
        ],
    },
    {
        "id": "D029424",
        "term": "Pulmonary Disease, Chronic Obstructive",
        "tree_numbers": ["C08.381.495.389"],
        "synonyms": ["copd", "chronic obstructive pulmonary disease", "chronic bronchitis", "emphysema"],
        "ancestors": [
            {"id": "D001982", "term": "Bronchial Diseases"},
            {"id": "D012140", "term": "Respiratory Tract Diseases"},
        ],
    },
    {
        "id": "D003924",
        "term": "Diabetes Mellitus, Type 2",
        "tree_numbers": ["C18.452.394.750.149", "C19.246.300"],
        "synonyms": [
            "type 2 diabetes",
            "type 2 diabetes mellitus",
            "diabetes mellitus type 2",
            "t2dm",
            "t2d",
            "dm2",
            "niddm",
            "non-insulin-dependent diabetes",
            "noninsulin-dependent diabetes",
            "adult-onset diabetes",
            "type ii diabetes",
        ],
        "ancestors": [
            {"id": "D003920", "term": "Diabetes Mellitus"},
            {"id": "D044882", "term": "Glucose Metabolism Disorders"},
            {"id": "D008659", "term": "Metabolic Diseases"},
            {"id": "D004700", "term": "Endocrine System Diseases"},
        ],
    },
    {
        "id": "D003922",
        "term": "Diabetes Mellitus, Type 1",
        "tree_numbers": ["C18.452.394.750.124", "C19.246.267", "C20.111.327"],
        "synonyms": [
            "type 1 diabetes",
            "type 1 diabetes mellitus",
            "t1dm",
            "t1d",
            "iddm",
            "juvenile diabetes",
        ],
        "ancestors": [
            {"id": "D003920", "term": "Diabetes Mellitus"},
            {"id": "D044882", "term": "Glucose Metabolism Disorders"},
            {"id": "D008659", "term": "Metabolic Diseases"},
            {"id": "D004700", "term": "Endocrine System Diseases"},
        ],
    },
    {
        "id": "D009765",
        "term": "Obesity",
        "tree_numbers": ["C18.654.726.750.500", "C23.888.144.699.500"],
        "synonyms": ["obesity", "obese", "morbid obesity", "severe obesity"],
        "ancestors": [
            {"id": "D008659", "term": "Metabolic Diseases"},
        ],
    },
    {
        "id": "D001943",
        "term": "Breast Neoplasms",
        "tree_numbers": ["C04.588.180", "C17.800.090.500"],
        "synonyms": [
            "breast cancer",
            "breast neoplasm",
            "breast neoplasms",
            "breast carcinoma",
            "mammary carcinoma",
            "mammary cancer",
            "mammary neoplasm",
            "her2-negative breast cancer",
            "her2-positive breast cancer",
            "er-positive breast cancer",
            "metastatic breast cancer",
            "ductal carcinoma",
            "lobular carcinoma",
        ],
        "ancestors": [
            {"id": "D001941", "term": "Breast Diseases"},
            {"id": "D009371", "term": "Neoplasms by Site"},
            {"id": "D009369", "term": "Neoplasms"},
        ],
    },
    {
        "id": "D064726",
        "term": "Triple Negative Breast Neoplasms",
        "tree_numbers": ["C04.588.180.800", "C17.800.090.500.800"],
        "synonyms": [
            "triple negative breast cancer",
            "triple-negative breast cancer",
            "triple negative breast neoplasms",
            "tnbc",
        ],
        "ancestors": [
            {"id": "D001943", "term": "Breast Neoplasms"},
            {"id": "D001941", "term": "Breast Diseases"},
            {"id": "D009371", "term": "Neoplasms by Site"},
            {"id": "D009369", "term": "Neoplasms"},
        ],
    },
    {
        "id": "D006973",
        "term": "Hypertension",
        "tree_numbers": ["C14.907.489"],
        "synonyms": [
            "hypertension",
            "high blood pressure",
            "elevated blood pressure",
            "elevated bp",
            "essential hypertension",
            "primary hypertension",
            "resistant hypertension",
            "arterial hypertension",
            "systemic hypertension",
            "htn",
        ],
        "ancestors": [
            {"id": "D014652", "term": "Vascular Diseases"},
            {"id": "D002318", "term": "Cardiovascular Diseases"},
        ],
    },
    {
        "id": "D006974",
        "term": "Hypertension, Malignant",
        "tree_numbers": ["C14.907.489.330"],
        "synonyms": ["malignant hypertension", "hypertensive emergency"],
        "ancestors": [
            {"id": "D006973", "term": "Hypertension"},
            {"id": "D014652", "term": "Vascular Diseases"},
            {"id": "D002318", "term": "Cardiovascular Diseases"},
        ],
    },
    {
        "id": "D006977",
        "term": "Hypertension, Renovascular",
        "tree_numbers": ["C14.907.489.631"],
        "synonyms": ["renovascular hypertension", "renal hypertension"],
        "ancestors": [
            {"id": "D006973", "term": "Hypertension"},
            {"id": "D014652", "term": "Vascular Diseases"},
            {"id": "D002318", "term": "Cardiovascular Diseases"},
        ],
    },
]

# Higher-level MeSH category descriptors exposed in search filters and hierarchy expansion
MESH_CATEGORIES: list[dict[str, str]] = [
    {"id": "D012140", "term": "Respiratory Tract Diseases"},
    {"id": "D001982", "term": "Bronchial Diseases"},
    {"id": "D007154", "term": "Immune System Diseases"},
    {"id": "D006967", "term": "Hypersensitivity"},
    {"id": "D003920", "term": "Diabetes Mellitus"},
    {"id": "D044882", "term": "Glucose Metabolism Disorders"},
    {"id": "D008659", "term": "Metabolic Diseases"},
    {"id": "D004700", "term": "Endocrine System Diseases"},
    {"id": "D009369", "term": "Neoplasms"},
    {"id": "D009371", "term": "Neoplasms by Site"},
    {"id": "D001941", "term": "Breast Diseases"},
    {"id": "D002318", "term": "Cardiovascular Diseases"},
    {"id": "D014652", "term": "Vascular Diseases"},
]

_DESCRIPTOR_BY_ID: dict[str, dict[str, Any]] = {d["id"]: d for d in MESH_DESCRIPTORS}
_CATEGORY_BY_ID: dict[str, dict[str, str]] = {c["id"]: c for c in MESH_CATEGORIES}


def normalize_mesh_text(text: str | None) -> str:
    """Normalize condition text for deterministic, punctuation-tolerant matching."""
    if not text:
        return ""
    cleaned = re.sub(r"[^a-z0-9]+", " ", str(text).lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def is_valid_mesh_id(mesh_id: str | None) -> bool:
    """Return True if string matches NLM MeSH descriptor/supplementary concept ID format."""
    if not mesh_id:
        return False
    return bool(MESH_ID_PATTERN.match(str(mesh_id).strip().upper()))


# Pre-compile normalized phrase patterns once at module import for fast batch pipeline runs
_COMPILED_DESCRIPTOR_PATTERNS: list[tuple[dict[str, Any], list[tuple[str, re.Pattern[str]]]]] = []
for _desc in MESH_DESCRIPTORS:
    _phrases = sorted(
        {
            normalize_mesh_text(_desc["term"]),
            *(normalize_mesh_text(s) for s in _desc["synonyms"]),
        },
        key=len,
        reverse=True,
    )
    _patterns = [
        (p, re.compile(rf"(?<!\w){re.escape(p)}(?!\w)"))
        for p in _phrases
        if p
    ]
    _COMPILED_DESCRIPTOR_PATTERNS.append((_desc, _patterns))

_COMPILED_CATEGORY_PATTERNS: list[tuple[dict[str, str], re.Pattern[str]]] = [
    (cat, re.compile(rf"(?<!\w){re.escape(normalize_mesh_text(cat['term']))}(?!\w)"))
    for cat in MESH_CATEGORIES
]


def _children_of(mesh_id: str) -> list[dict[str, Any]]:
    """Return all curated descriptors listing `mesh_id` among their ancestors."""
    return [
        desc
        for desc in MESH_DESCRIPTORS
        if any(anc["id"] == mesh_id for anc in desc["ancestors"])
    ]


def extract_mesh_from_study(study: dict[str, Any]) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """Extract MeSH descriptors and ancestors directly from ClinicalTrials.gov v2 JSON."""
    derived = study.get("derivedSection") or {}
    browse = derived.get("conditionBrowseModule") or {}

    terms: list[dict[str, str]] = []
    seen_terms: set[str] = set()
    for item in browse.get("meshes") or []:
        mesh_id = str(item.get("id", "")).strip().upper()
        term = str(item.get("term", "")).strip()
        if is_valid_mesh_id(mesh_id) and term and mesh_id not in seen_terms:
            seen_terms.add(mesh_id)
            terms.append({"id": mesh_id, "term": term, "source": "ctgov"})

    ancestors: list[dict[str, str]] = []
    seen_anc: set[str] = set()
    for item in browse.get("ancestors") or []:
        mesh_id = str(item.get("id", "")).strip().upper()
        term = str(item.get("term", "")).strip()
        if is_valid_mesh_id(mesh_id) and term and mesh_id not in seen_anc:
            seen_anc.add(mesh_id)
            ancestors.append({"id": mesh_id, "term": term})

    return terms, ancestors


def map_text_to_mesh(text: str | None) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """Map free-text condition(s), diagnosis, or MeSH ID to curated descriptors & ancestors."""
    if not text or not str(text).strip():
        return [], []

    raw_upper = str(text).strip().upper()
    # Direct MeSH ID lookup (e.g. "D003924" or "D012140")
    if is_valid_mesh_id(raw_upper):
        if raw_upper in _DESCRIPTOR_BY_ID:
            desc = _DESCRIPTOR_BY_ID[raw_upper]
            return (
                [{"id": desc["id"], "term": desc["term"], "source": "taxonomy"}],
                [{"id": a["id"], "term": a["term"]} for a in desc["ancestors"]],
            )
        if raw_upper in _CATEGORY_BY_ID:
            cat = _CATEGORY_BY_ID[raw_upper]
            return ([{"id": cat["id"], "term": cat["term"], "source": "taxonomy"}], [])
        return [], []

    norm = normalize_mesh_text(text)
    if not norm:
        return [], []

    terms: list[dict[str, str]] = []
    seen_terms: set[str] = set()
    ancestors: list[dict[str, str]] = []
    seen_anc: set[str] = set()

    for desc, patterns in _COMPILED_DESCRIPTOR_PATTERNS:
        if any(pat.search(norm) for _, pat in patterns):
            if desc["id"] not in seen_terms:
                seen_terms.add(desc["id"])
                terms.append({"id": desc["id"], "term": desc["term"], "source": "taxonomy"})
            for anc in desc["ancestors"]:
                if anc["id"] not in seen_anc:
                    seen_anc.add(anc["id"])
                    ancestors.append({"id": anc["id"], "term": anc["term"]})

    # If no specific descriptor matched, check higher-level category names
    if not terms:
        for cat, pat in _COMPILED_CATEGORY_PATTERNS:
            if pat.search(norm) and cat["id"] not in seen_terms:
                seen_terms.add(cat["id"])
                terms.append({"id": cat["id"], "term": cat["term"], "source": "taxonomy"})

    return terms, ancestors


def map_study_conditions_to_mesh(
    study: dict[str, Any],
    conditions_list: list[str] | None = None,
    primary_condition: str | None = None,
) -> dict[str, Any]:
    """Build merged MeSH terms, ancestors, and flat ID list for one trial study.

    Authoritative ClinicalTrials.gov v2 `derivedSection` entries take precedence;
    the curated taxonomy fills gaps for offline sample data and unannotated studies,
    and attaches ancestor links for known descriptors.
    """
    terms_by_id: dict[str, dict[str, str]] = {}
    anc_by_id: dict[str, dict[str, str]] = {}

    ctgov_terms, ctgov_anc = extract_mesh_from_study(study)
    for t in ctgov_terms:
        terms_by_id[t["id"]] = t
        # Enrich taxonomy-known descriptors with curated ancestors if API omitted them
        known = _DESCRIPTOR_BY_ID.get(t["id"])
        if known:
            for a in known["ancestors"]:
                anc_by_id.setdefault(a["id"], {"id": a["id"], "term": a["term"]})
    for a in ctgov_anc:
        anc_by_id.setdefault(a["id"], a)

    text_inputs = [*(conditions_list or [])]
    if primary_condition:
        text_inputs.append(primary_condition)

    for raw_cond in text_inputs:
        tax_terms, tax_anc = map_text_to_mesh(raw_cond)
        for t in tax_terms:
            # Never overwrite an authoritative `ctgov` term with `taxonomy`
            terms_by_id.setdefault(t["id"], t)
        for a in tax_anc:
            anc_by_id.setdefault(a["id"], a)

    # Avoid duplicating a descriptor ID inside its own ancestors list
    for tid in list(anc_by_id):
        if tid in terms_by_id:
            del anc_by_id[tid]

    mesh_terms = list(terms_by_id.values())
    mesh_ancestors = list(anc_by_id.values())
    mesh_ids = sorted({*(t["id"] for t in mesh_terms), *(a["id"] for a in mesh_ancestors)})

    return {
        "mesh_terms": mesh_terms,
        "mesh_ancestors": mesh_ancestors,
        "mesh_ids": mesh_ids,
    }


def expand_mesh_query(query: str | None) -> dict[str, Any]:
    """Expand a user condition/diagnosis/MeSH-ID query into synonym & hierarchy ID sets.

    Returns:
        descriptor_ids: MeSH IDs representing the exact same concept / synonym
        hierarchy_ids:  MeSH IDs for broader ancestor categories and their children
        all_mesh_ids:   Union of descriptor_ids and hierarchy_ids
        matched_terms:  Structured [{id, term, relation}] summaries for UI display
        expanded_labels: Lowercase labels useful as fallback text hints
    """
    raw = (query or "").strip()
    empty = {
        "query": raw,
        "descriptor_ids": [],
        "hierarchy_ids": [],
        "all_mesh_ids": [],
        "matched_terms": [],
        "expanded_labels": [],
    }
    if not raw:
        return empty

    raw_upper = raw.upper()
    descriptor_ids: set[str] = set()
    hierarchy_ids: set[str] = set()
    matched_terms: list[dict[str, str]] = []
    seen_matched: set[str] = set()
    expanded_labels: set[str] = set()

    def add_matched(mesh_id: str, term: str, relation: str) -> None:
        if mesh_id not in seen_matched:
            seen_matched.add(mesh_id)
            matched_terms.append({"id": mesh_id, "term": term, "relation": relation})

    # 1) Direct MeSH ID query
    if is_valid_mesh_id(raw_upper):
        if raw_upper in _DESCRIPTOR_BY_ID:
            desc = _DESCRIPTOR_BY_ID[raw_upper]
            descriptor_ids.add(desc["id"])
            add_matched(desc["id"], desc["term"], "descriptor")
            expanded_labels.add(desc["term"].lower())
            expanded_labels.update(s.lower() for s in desc["synonyms"])
            for child in _children_of(desc["id"]):
                hierarchy_ids.add(child["id"])
                add_matched(child["id"], child["term"], "descendant")
                expanded_labels.add(child["term"].lower())
        elif raw_upper in _CATEGORY_BY_ID:
            cat = _CATEGORY_BY_ID[raw_upper]
            hierarchy_ids.add(cat["id"])
            add_matched(cat["id"], cat["term"], "category")
            expanded_labels.add(cat["term"].lower())
            for child in _children_of(cat["id"]):
                hierarchy_ids.add(child["id"])
                add_matched(child["id"], child["term"], "descendant")
                expanded_labels.add(child["term"].lower())
        else:
            # Valid NLM MeSH ID not in curated catalog: still allow direct DB match
            descriptor_ids.add(raw_upper)
            add_matched(raw_upper, raw_upper, "descriptor")
    else:
        norm = normalize_mesh_text(raw)
        if not norm:
            return empty

        # 2) Check curated specific descriptors (exact term or synonym)
        matched_descriptors: list[dict[str, Any]] = []
        for desc, patterns in _COMPILED_DESCRIPTOR_PATTERNS:
            if any(pat.search(norm) for _, pat in patterns):
                matched_descriptors.append(desc)

        for desc in matched_descriptors:
            descriptor_ids.add(desc["id"])
            add_matched(desc["id"], desc["term"], "descriptor")
            expanded_labels.add(desc["term"].lower())
            expanded_labels.update(s.lower() for s in desc["synonyms"])
            for child in _children_of(desc["id"]):
                if child["id"] not in descriptor_ids:
                    hierarchy_ids.add(child["id"])
                    add_matched(child["id"], child["term"], "descendant")
                    expanded_labels.add(child["term"].lower())

        # 3) Check broader category names only when no specific descriptor matched
        # (prevents e.g. "Diabetes Mellitus, Type 2" from widening to "Diabetes Mellitus" + T1DM)
        if not matched_descriptors:
            for cat, pat in _COMPILED_CATEGORY_PATTERNS:
                if pat.search(norm):
                    hierarchy_ids.add(cat["id"])
                    add_matched(cat["id"], cat["term"], "category")
                    expanded_labels.add(cat["term"].lower())
                    for child in _children_of(cat["id"]):
                        if child["id"] not in descriptor_ids:
                            hierarchy_ids.add(child["id"])
                            add_matched(child["id"], child["term"], "descendant")
                            expanded_labels.add(child["term"].lower())

        # 4) Include direct ancestors of matched descriptors for UI transparency (not over-broadening
        # sibling matches; only used as display context in the banner)
        if matched_descriptors and not any(m["relation"] == "category" for m in matched_terms):
            for desc in matched_descriptors:
                for anc in desc["ancestors"][:2]:
                    add_matched(anc["id"], anc["term"], "ancestor")

    return {
        "query": raw,
        "descriptor_ids": sorted(descriptor_ids),
        "hierarchy_ids": sorted(hierarchy_ids - descriptor_ids),
        "all_mesh_ids": sorted(descriptor_ids | hierarchy_ids),
        "matched_terms": matched_terms,
        "expanded_labels": sorted(expanded_labels),
    }


def list_mesh_categories() -> list[dict[str, str]]:
    """Return curated broader MeSH ancestor categories for filter dropdowns."""
    return [dict(c) for c in MESH_CATEGORIES]


def search_mesh_catalog(query: str = "", limit: int = 20) -> list[dict[str, Any]]:
    """Search the curated MeSH catalog by ID, preferred term, or synonym."""
    q_norm = normalize_mesh_text(query)
    q_upper = (query or "").strip().upper()
    hits: list[dict[str, Any]] = []

    for desc in MESH_DESCRIPTORS:
        haystack = " ".join(
            [
                desc["id"].lower(),
                normalize_mesh_text(desc["term"]),
                *(normalize_mesh_text(s) for s in desc["synonyms"]),
            ]
        )
        if not q_norm or q_norm in haystack or q_upper == desc["id"]:
            hits.append(
                {
                    "id": desc["id"],
                    "term": desc["term"],
                    "kind": "descriptor",
                    "synonyms": list(desc["synonyms"][:5]),
                    "ancestors": [dict(a) for a in desc["ancestors"]],
                }
            )

    for cat in MESH_CATEGORIES:
        if (
            not q_norm
            or q_norm in normalize_mesh_text(cat["term"])
            or q_upper == cat["id"]
        ):
            hits.append(
                {
                    "id": cat["id"],
                    "term": cat["term"],
                    "kind": "category",
                    "synonyms": [],
                    "ancestors": [],
                }
            )

    return hits[: max(1, min(limit, 50))]
