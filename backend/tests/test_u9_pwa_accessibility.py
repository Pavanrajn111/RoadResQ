"""Stage U9 tests: PWA manifest/icons, offline fallback, static-only service worker, zero CDNs, and accessibility."""

from __future__ import annotations

import json
from pathlib import Path


def test_pwa_manifest_icons_offline_and_service_worker(client):
    manifest_res = client.get("/static/manifest.webmanifest")
    assert manifest_res.status_code == 200
    manifest = json.loads(manifest_res.data.decode("utf-8"))
    assert manifest["name"] == "RoadResQ"
    assert len(manifest["icons"]) == 2
    for icon in manifest["icons"]:
        icon_res = client.get(icon["src"])
        assert icon_res.status_code == 200
        assert icon_res.data[:4] == b"\x89PNG"

    offline_res = client.get("/offline")
    assert offline_res.status_code == 200
    assert b"You appear to be offline" in offline_res.data
    assert b"112" in offline_res.data

    sw_res = client.get("/sw.js")
    assert sw_res.status_code == 200
    assert "javascript" in sw_res.content_type
    assert b"/offline" in sw_res.data
    assert b"/api/" in sw_res.data


def test_zero_external_cdn_links_in_templates_and_accessibility_css(client):
    templates_dir = Path(__file__).resolve().parents[1] / "app" / "templates"
    forbidden = ("cdn.jsdelivr.net", "unpkg.com", "cdnjs.cloudflare.com", "fonts.googleapis.com", "fonts.gstatic.com")
    for tpl in templates_dir.rglob("*.html"):
        text = tpl.read_text(encoding="utf-8")
        for host in forbidden:
            assert host not in text, f"Forbidden CDN {host} found in {tpl}"

    for route in ("/", "/login", "/register", "/help", "/offline"):
        res = client.get(route)
        assert res.status_code == 200
        assert b"Skip to main content" in res.data
        assert b'id="main-content"' in res.data

    css_res = client.get("/static/css/theme.css")
    assert css_res.status_code == 200
    assert b"prefers-reduced-motion" in css_res.data
    assert b":focus-visible" in css_res.data
    assert b"44px" in css_res.data
