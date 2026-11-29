from pathlib import Path
import argparse
import json
import re


HERE = Path(__file__).resolve().parent


def read(name: str) -> str:
    return (HERE / name).read_text(encoding="utf-8")


def swap_chunk(value: str, start: str, end: str, replacement: str) -> str:
    first = value.index(start)
    last = value.index(end, first + len(start))
    return value[:first] + replacement + value[last:]


def render_preview(source: Path, concept: str = "") -> str:
    html = source.read_text(encoding="utf-8")
    html = html.replace("</title>", '</title>\n<link rel="icon" href="data:,">', 1)
    html = html.replace("</style>\n</head>", "</style>\n<style>\n[hidden]{display:none!important}\n" + read("layout.css") + read("concepts.css") + "</style>\n</head>", 1)
    html = swap_chunk(html, "<header>", "<script>", read("shell.html") + "\n")
    details = re.search(r'(<script id="data" type="application/json">)(.*?)(</script>)', html, re.S)
    assert details
    data = json.loads(details[2])
    manifest = data["manifest"]
    manifest["target_root"] = re.split(r"[\\/]", manifest["target_root"])[-1]
    encoded = json.dumps(data, separators=(",", ":"), ensure_ascii=True).replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")
    html = html[:details.start(2)] + encoded + html[details.end(2):]
    html = swap_chunk(html, "// ---------- header ----------", "function counts()", "")
    html = swap_chunk(html, "// ---------- graph ----------", "// ---------- drawer ----------", read("topology.js") + "\n" + read("workspace.js") + "\n")
    html = swap_chunk(html, "function openDrawer(id, sibs)", "if ((D.warnings || []).length)", read("drawer.js") + "\n")
    html = html.replace('<h3>${esc(f.title)}</h3>', '<h3 id="finding-identity">${esc(f.title)}</h3>')
    html = html.replace('${esc(f.criticality)} · ${f.risk_score}</span>', '${esc(labelSeverity(f))} · ${f.risk_score}</span>')
    html = html.replace('v-${esc(f.verdict)}">${esc(f.verdict)}</span>', 'v-${esc(f.verdict)}">${esc(labelVerdict(f))}</span>')
    html = html.replace('${f.verified ? "" : \u0060<span class="tag">${t("unverified")}</span>\u0060}</div>', '<span class="review-state">${esc(reviewStatus(f))}</span></div>')
    html = html.replace('${t("t_" + k)}</button>', '${k === "auditor" && !f.reviewed_by_council ? s("evidence_label") : t("t_" + k)}</button>')
    html = html.replace('data-tab="${k}" class=', 'data-tab="${k}" aria-pressed="${k === currentTab}" class=')
    html = html.replace('${LANG === "fr" ? "Aucune correction : la sortie du conseil a passé toutes les vérifications." : "No correction: the council output passed every check."}', '${s("no_notes")}')
    html = html.replace('<h4>${LANG === "fr" ? "Lignes citées (vérifiées)" : "Cited lines (verified)"}</h4>',
                        '<h4>${LANG === "fr" ? "Lignes citées" : "Cited source lines"}</h4>')
    html = html.replace('${k === "DISMISSED" ? t("dismissed") : k === "unverified" ? t("unverified") : k}',
                        '${k === "DISMISSED" ? s("dismissed") : k === "unverified" ? s("unverified") : s(kindLabels[k] || k)}')
    html = html.replace("header(); gauge(); counts(); coverage(); table(); graph();",
                        read("concepts.js") + "\nheader(); counts(); coverage(); table(); wireTopology(); wireConcept();")
    if concept:
        html = html.replace("<body>", f'<body data-concept="{concept}">', 1)
        html = html.replace('let LANG = "fr";', 'let LANG = "en";', 1)
    assert 'id="finding-identity"' in html
    assert 'esc(reviewStatus(f))}</span></div>' in html
    assert "window.__preaudit" in html
    return html


def main() -> None:
    arguments = argparse.ArgumentParser()
    arguments.add_argument("source", type=Path)
    arguments.add_argument("output", type=Path)
    arguments.add_argument("--concept", choices=("map", "trace", "queue"), default="")
    options = arguments.parse_args()
    options.output.write_text(render_preview(options.source, options.concept), encoding="utf-8")


if __name__ == "__main__":
    main()
