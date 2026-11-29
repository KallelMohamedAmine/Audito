"""Build the ANCS knowledge base from the official PDFs.

Owner: Kallel (TASKS.md §5.3 step 1).

    python scripts/build_kb.py --referentiel kb/sources/Referentiel_Audit_3.1.pdf
    python scripts/build_kb.py --referentiel ... --no-embed      # skip bge-m3 embeddings

Inputs : ANCS Référentiel d'Audit v3.1 (PDF, a table per page).
Outputs: kb/controls.json   93 ControlRecords (asserted 37/8/14/34)
         kb/embeddings.npy  bge-m3 vectors, row i = controls.json[i]
         kb/manifest.json   sources, date, sha256, counts
kb/scales.json and kb/title_overrides.json are hand-written (not generated).

How the table is read: each page holds one table whose first row is the header
(Réf / Titre / Description / Vérifications à effectuer / Moyen de vérification / Preuves).
The column count varies per page, so every column is mapped to the nearest header
on its left. A row whose first cell is a control id ("8.22") starts a control;
rows with an empty first cell continue the current one (rows split across pages).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import date
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from preaudit.models import ControlRecord  # noqa: E402

REFERENTIEL_URL = "https://www.ancs.tn/sites/default/files/2024-04/Referentiel_Audit%203.1.pdf"
MODELE_URL = "https://www.ancs.tn/sites/default/files/2024-04/Modele%20rapport%202.1.pdf"
EXPECTED = {"5": 37, "6": 8, "7": 14, "8": 34}
ID_RE = re.compile(r"^\s*([5-8])\.(\d{1,2})\s*$")
DOMAIN_RE = re.compile(r"^\s*([5-8])\s*$")
BULLET = ""
FIELDS = ("title", "description", "verifications", "moyens", "preuves")


def header_field(text: str) -> str | None:
    t = (text or "").lower()
    if "réf" in t or "ref" in t:
        return "ref"
    if "titre" in t:
        return "title"
    if "description" in t:
        return "description"
    if "vérification" in t and "moyen" not in t:
        return "verifications"
    if "moyen" in t:
        return "moyens"
    if "preuve" in t:
        return "preuves"
    return None


def column_map(header: list[str | None]) -> list[str]:
    """Map every column index to a field.

    Unnamed columns take the nearest named header on the LEFT (verification text
    overflows to the right), except between "Titre" and "Description": there the
    description text sits in the unnamed column just before its header.
    """
    named = [header_field(c or "") for c in header]
    fields: list[str] = []
    current = "ref"
    for i, f in enumerate(named):
        if f:
            current = f
            fields.append(f)
            continue
        nxt = next((n for n in named[i + 1:] if n), None)
        fields.append("description" if current == "title" and nxt == "description" else current)
    return fields


def clean(text: str) -> str:
    text = text.replace("’", "'").replace("\xa0", " ")
    return re.sub(r"\s+", " ", text).strip()


def split_items(raw: str) -> list[str]:
    """Split a cell's accumulated text into list items (bullets, then 'Si ' sentences)."""
    parts = [clean(p) for p in raw.split(BULLET)]
    items: list[str] = []
    for p in parts:
        if not p:
            continue
        # verifications are often several "Si ..." clauses in one bullet
        sub = re.split(r"(?<=[,;.])\s+(?=Si\s)", p)
        items.extend(s.strip(" ,;") for s in sub if s.strip(" ,;"))
    return items


def parse_referentiel(pdf_path: Path) -> tuple[list[dict], dict[str, str]]:
    doc = pymupdf.open(pdf_path)
    controls: dict[str, dict] = {}
    order: list[str] = []
    domains: dict[str, str] = {}
    current: str | None = None
    for pno in range(doc.page_count):
        for table in doc[pno].find_tables().tables:
            rows = table.extract()
            if not rows:
                continue
            header = [c or "" for c in rows[0]]
            if not any(header_field(h) == "verifications" for h in header):
                continue  # not a control table (e.g. version history)
            cmap = column_map(header)
            for row in rows[1:]:
                cells = [c or "" for c in row]
                first = cells[0].strip()
                if first in ("ISO", "27002"):
                    continue
                dom = DOMAIN_RE.match(first)
                if dom:
                    name = next((clean(c) for c in cells[1:] if clean(c)), "")
                    domains[dom.group(1)] = f"{dom.group(1)}. {name}" if name else dom.group(1)
                    current = None
                    continue
                m = ID_RE.match(first)
                if m:
                    current = f"{m.group(1)}.{m.group(2)}"
                    if current not in controls:
                        controls[current] = {f: [] for f in FIELDS} | {"pages": set()}
                        order.append(current)
                if current is None:
                    continue
                rec = controls[current]
                rec["pages"].add(pno + 1)
                for idx, cell in enumerate(cells[1:], start=1):
                    field = cmap[idx] if idx < len(cmap) else cmap[-1]
                    if field in FIELDS and cell.strip():
                        rec[field].append(cell)
    # Fallback: a domain heading row that is not inside a parsed table (domain 6 in v3.1)
    # is taken from the page text: a line "6" followed by "Contrôles ...".
    if len(domains) < len(EXPECTED):
        full = "\n".join(doc[p].get_text() for p in range(doc.page_count))
        for m in re.finditer(r"(?m)^\s*([5-8])\s*\n\s*(Contr[ôo]les[^\n]+)", full):
            domains.setdefault(m.group(1), f"{m.group(1)}. {clean(m.group(2))}")
    out = []
    for cid in order:
        rec = controls[cid]
        out.append({
            "id": cid,
            "title": clean(" ".join(rec["title"])),
            "description": clean(" ".join(rec["description"])),
            "verifications": split_items("\n".join(rec["verifications"])),
            "moyens": split_items("\n".join(rec["moyens"])),
            "preuves": split_items("\n".join(rec["preuves"])),
            "source_pages": sorted(rec["pages"]),
        })
    return out, domains


def sort_key(cid: str) -> tuple[int, int]:
    a, b = cid.split(".")
    return int(a), int(b)


def check_counts(records: list[dict]) -> list[str]:
    errors = []
    ids = {r["id"] for r in records}
    for dom, n in EXPECTED.items():
        expected = {f"{dom}.{i}" for i in range(1, n + 1)}
        missing, extra = expected - ids, {i for i in ids if i.startswith(dom + ".")} - expected
        if missing:
            errors.append(f"domain {dom}: missing {sorted(missing, key=sort_key)}")
        if extra:
            errors.append(f"domain {dom}: unexpected {sorted(extra, key=sort_key)}")
    return errors


def embed(texts: list[str], host: str, model: str = "bge-m3"):
    import numpy as np
    from ollama import Client

    client = Client(host=host)
    vectors = []
    for i in range(0, len(texts), 16):
        vectors.extend(client.embed(model=model, input=texts[i:i + 16]).embeddings)
    return np.array(vectors, dtype="float32")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--referentiel", type=Path, default=Path("kb/sources/Referentiel_Audit_3.1.pdf"))
    ap.add_argument("--out", type=Path, default=Path("kb"))
    ap.add_argument("--no-embed", action="store_true", help="skip bge-m3 embeddings")
    ap.add_argument("--ollama-host", default="http://127.0.0.1:11434")
    args = ap.parse_args()

    records, domains = parse_referentiel(args.referentiel)

    overrides_path = args.out / "title_overrides.json"
    overrides = json.loads(overrides_path.read_text(encoding="utf-8")) if overrides_path.exists() else {}
    for r in records:
        r["domain"] = domains.get(r["id"].split(".")[0], r["id"].split(".")[0])
        if r["id"] in overrides:
            r["title"] = overrides[r["id"]]

    errors = check_counts(records)
    empty = [r["id"] for r in records if not r["verifications"]]
    if empty:
        print(f"WARNING: controls with no verifications extracted: {empty}")
    if errors:
        print("KB BUILD FAILED:\n  " + "\n  ".join(errors))
        return 1

    records.sort(key=lambda r: sort_key(r["id"]))
    validated = [ControlRecord(**r).model_dump() for r in records]  # schema check
    args.out.mkdir(parents=True, exist_ok=True)
    controls_json = json.dumps(validated, ensure_ascii=False, indent=2)
    (args.out / "controls.json").write_text(controls_json, encoding="utf-8")

    embedded = False
    if not args.no_embed:
        import numpy as np

        texts = [f"{r['id']} {r['title']}. {r['description']} {' '.join(r['verifications'])}" for r in validated]
        np.save(args.out / "embeddings.npy", embed(texts, args.ollama_host))
        embedded = True

    manifest = {
        "built": date.today().isoformat(),
        "sources": {"referentiel_v3.1": REFERENTIEL_URL, "modele_rapport_v2.1": MODELE_URL},
        "controls_sha256": hashlib.sha256(controls_json.encode("utf-8")).hexdigest(),
        "counts": {d: sum(r["id"].startswith(d + ".") for r in validated) for d in EXPECTED},
        "domains": domains,
        "embeddings": {"model": "bge-m3", "file": "embeddings.npy"} if embedded else None,
        "title_overrides_applied": sorted(overrides, key=sort_key),
        "note": "Derived from public ANCS documents for a non-certifying pre-audit tool. See kb/REVIEW.md.",
    }
    (args.out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"OK: {len(validated)} controls {manifest['counts']} -> {args.out}/controls.json"
          + (" + embeddings.npy" if embedded else " (no embeddings)"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
