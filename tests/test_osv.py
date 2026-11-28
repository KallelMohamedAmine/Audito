"""Tests for intel/osv.py (Swizzy). No real network: a MockTransport stands in for OSV.dev."""
import json
import time
from pathlib import Path

import httpx

from preaudit.intel import osv
from preaudit.models import Evidence, Fact, FactKind


def _dep(name: str, version: str | None, pinned: bool = True, eco: str = "PyPI") -> Fact:
    return Fact(kind=FactKind.DEPENDENCY, subject=f"dep:{eco.lower()}/{name}",
                attrs={"ecosystem": eco, "name": name, "version": version, "pinned": pinned},
                evidence=Evidence(file="requirements.txt", line=1, snippet=f"{name}=={version}"))


def test_osv_offline_uses_cache(tmp_path: Path):
    key = "pypi/flask@2.0.1"
    vulns = [{"id": "GHSA-test-0001", "summary": "fake", "aliases": [], "score": 7.5, "severity": "HIGH", "fixed": ["2.2.5"]}]
    osv._cache_put(tmp_path, key, vulns)
    cached = json.loads(osv._cache_file(tmp_path, key).read_text(encoding="utf-8"))
    cached["fetched_at"] = time.time() - 10 * osv.TTL_S            # stale: still used offline
    osv._cache_file(tmp_path, key).write_text(json.dumps(cached), encoding="utf-8")

    def boom(request):  # any network use fails the test
        raise AssertionError("network used in offline mode")

    out = osv.lookup_vulns([_dep("flask", "2.0.1"), _dep("requests", "2.31.0")], offline=True,
                           cache_dir=tmp_path, client=httpx.Client(transport=httpx.MockTransport(boom)))
    assert out == {key: vulns}
    assert osv.last_warnings and "offline" in osv.last_warnings[0]


def test_osv_online_batch_details_and_cache(tmp_path: Path):
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(f"{request.method} {request.url.path}")
        if request.url.path == "/v1/querybatch":
            body = json.loads(request.content)
            assert [q["package"]["name"] for q in body["queries"]] == ["flask", "pyyaml"]  # unpinned not sent
            return httpx.Response(200, json={"results": [{"vulns": [{"id": "GHSA-aaaa"}]}, {}]})
        assert request.url.path == "/v1/vulns/GHSA-aaaa"
        return httpx.Response(200, json={
            "id": "GHSA-aaaa", "summary": "Fake advisory", "aliases": ["CVE-0000-0001"],
            "severity": [{"type": "CVSS_V3", "score": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N"}],
            "affected": [{"package": {"ecosystem": "PyPI", "name": "Flask"},
                          "ranges": [{"type": "ECOSYSTEM", "events": [{"introduced": "0"}, {"fixed": "2.2.5"}]}]}]})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    deps = [_dep("flask", "2.0.1"), _dep("pyyaml", "6.0.1"), _dep("requests", None, pinned=False)]
    out = osv.lookup_vulns(deps, cache_dir=tmp_path, client=client)
    (v,) = out["pypi/flask@2.0.1"]
    assert v == {"id": "GHSA-aaaa", "summary": "Fake advisory", "aliases": ["CVE-0000-0001"], "score": 7.5,
                 "severity": None, "fixed": ["2.2.5"]}
    assert "pypi/pyyaml@6.0.1" not in out
    assert calls == ["POST /v1/querybatch", "GET /v1/vulns/GHSA-aaaa"]
    # second run: everything from the cache (including the clean pyyaml answer), no network
    calls.clear()
    assert osv.lookup_vulns(deps, cache_dir=tmp_path, client=client) == out and calls == []


def test_osv_network_error_is_a_warning(tmp_path: Path):
    def down(request):
        raise httpx.ConnectError("venue wifi")

    out = osv.lookup_vulns([_dep("flask", "2.0.1")], cache_dir=tmp_path,
                           client=httpx.Client(transport=httpx.MockTransport(down)))
    assert out == {} and "unavailable" in osv.last_warnings[-1]


def test_cvss3_scores():
    assert osv.cvss3_score("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H") == 9.8
    assert osv.cvss3_score("CVSS:3.1/AV:N/AC:L/PR:N/UI:R/S:C/C:L/I:L/A:N") == 6.1
    assert osv.cvss3_score("CVSS:3.1/AV:L/AC:H/PR:H/UI:R/S:U/C:N/I:N/A:N") == 0.0
    assert osv.cvss3_score("CVSS:4.0/AV:N") is None
