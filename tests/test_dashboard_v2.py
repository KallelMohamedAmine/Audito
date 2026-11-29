"""Dashboard v2 (React + Astryx build): sidebar views, logo, ANCS source links, FR/EN PDF report, English PDF."""
import json
import re

from preaudit.config import KB_DIR
from preaudit.rag.kb import KB
from preaudit.render import write_outputs
from preaudit.render.dashboard import ANCS_SOURCES, REPORT_FILES, render_dashboard
from tests.test_render import sample_result


def data_of(html: str) -> dict:
    return json.loads(re.search(r'<script id="data" type="application/json">(.*?)</script>', html, re.S).group(1))


def test_six_views_and_report_menu_are_present():
    html = render_dashboard(sample_result(), KB.load(KB_DIR))
    assert '<div id="root">' in html
    for label in ("Overview", "System map", "Findings", "ANCS coverage", "Action plan", "Method"):
        assert f'"{label}"' in html, label                              # nav labels in the built UI
    assert "PDF report" in html and "Reference version, for the ANCS audit" in html


def test_built_with_astryx_and_fully_inlined():
    html = render_dashboard(sample_result(), KB.load(KB_DIR))
    assert "data-astryx-theme" in html and '"audito"' in html          # Astryx components + the audito theme
    assert not re.search(r"<script[^>]+src=", html) and not re.search(r'<link[^>]+href="https?:', html)
    assert html.lower().count("</script") == 2                         # data + bundle: the bundle never closes its tag early


def test_english_ui_with_logo_and_audito_disclaimer():
    html = render_dashboard(sample_result(), KB.load(KB_DIR))
    assert '<html lang="en">' in html
    assert '<template id="logo-mark">' in html and 'class="ring-red"' in html and 'class="ring-blue"' in html
    assert '<template id="logo-wordmark">' in html and 'aria-label="AUDITO"' in html
    assert 'rel="icon" href="data:image/svg+xml;base64,' in html
    assert "Audito does not replace the regulatory audit" in html
    assert "Pre-audit —" not in html


def test_ancs_sources_and_control_pages_in_data():
    data = data_of(render_dashboard(sample_result(), KB.load(KB_DIR)))
    assert data["ancs"] == ANCS_SOURCES
    assert data["ancs"]["referentiel"].startswith("https://www.ancs.tn/")
    assert data["control_pages"]["8.22"] == 88          # where 8.22 sits in the official PDF
    assert len(data["control_pages"]) == 93
    assert data["reports"] == REPORT_FILES


def test_brand_palette_blue_red_black():
    html = render_dashboard(sample_result(), KB.load(KB_DIR))
    for colour in ("#2868E1", "#D82E46", "#0C0C0C"):                  # the logo's blue, red and black
        assert colour in html, colour


def test_english_pdf_written_next_to_french(tmp_path):
    import pymupdf

    write_outputs(sample_result(), tmp_path)
    for lang in ("fr", "en"):
        for kind in ("md", "html", "pdf"):
            assert (tmp_path / REPORT_FILES[lang][kind]).is_file(), (lang, kind)
    text = pymupdf.open(tmp_path / REPORT_FILES["en"]["pdf"])[0].get_text()
    assert "Security pre-audit report" in text and "Pre-audit" in text
