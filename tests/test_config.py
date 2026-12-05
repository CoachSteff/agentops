"""Config loading, validation, save, and security-hardening tests."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from agentops import config as config_mod
from agentops import paths as paths_mod
from agentops.config import (
    AgentOpsConfig,
    Service,
    bootstrap_user_dir,
    load_config,
    resolve_icon,
    save_config,
)


@pytest.fixture
def fake_home(tmp_path, monkeypatch):
    """Redirect USER_DIR and derived paths into a temp dir for isolation."""
    user_dir = tmp_path / ".agentops"
    config_file = user_dir / "services.yaml"
    icons_dir = user_dir / "icons"
    state_file = user_dir / "state.json"

    for name, value in [
        ("USER_DIR", user_dir),
        ("CONFIG_FILE", config_file),
        ("ICONS_DIR", icons_dir),
        ("STATE_FILE", state_file),
    ]:
        monkeypatch.setattr(paths_mod, name, value)

    for name in ("USER_DIR", "CONFIG_FILE", "ICONS_DIR"):
        monkeypatch.setattr(
            config_mod,
            name,
            locals()[name.lower() if name != "USER_DIR" else "user_dir"],
        )

    return user_dir


def _write_yaml(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data))


# A1 — first launch creates dir, copies default yaml + icons, loads config
def test_a1_first_launch_bootstrap(fake_home):
    cfg = load_config()

    assert fake_home.exists()
    assert (fake_home / "services.yaml").exists()
    assert (fake_home / "icons").exists()
    assert isinstance(cfg, AgentOpsConfig)
    assert cfg.services, "default config should have at least one service"


# A2 — second launch does not overwrite existing yaml or icons
def test_a2_second_launch_preserves_user_edits(fake_home):
    bootstrap_user_dir()
    user_yaml = fake_home / "services.yaml"
    user_yaml.write_text("version: 1\nservices: []\n")
    custom_icon = fake_home / "icons" / "custom.svg"
    custom_icon.write_text("<svg/>")

    bootstrap_user_dir()

    assert user_yaml.read_text() == "version: 1\nservices: []\n"
    assert custom_icon.read_text() == "<svg/>"


# A3 — malformed YAML raises, does not silently pass
def test_a3_malformed_yaml_raises(fake_home):
    bootstrap_user_dir()
    (fake_home / "services.yaml").write_text("version: 1\nservices: [unclosed")

    with pytest.raises(yaml.YAMLError):
        load_config()


# A4 — duplicate service ids rejected
def test_a4_duplicate_ids_rejected():
    with pytest.raises(ValidationError, match="unique"):
        AgentOpsConfig(
            services=[
                Service(id="a", name="A", url="http://x"),
                Service(id="a", name="A2", url="http://y"),
            ]
        )


# A5 — whitespace / empty / bad-shape ids rejected
def test_a5_whitespace_id_rejected():
    with pytest.raises(ValidationError):
        Service(id="has space", name="x", url="http://x")


def test_a5_empty_id_rejected():
    with pytest.raises(ValidationError):
        Service(id="", name="x", url="http://x")


def test_a5_uppercase_id_rejected():
    with pytest.raises(ValidationError):
        Service(id="UpperCase", name="x", url="http://x")


def test_a5_reserved_id_rejected():
    with pytest.raises(ValidationError, match="reserved"):
        Service(id="settings", name="x", url="http://x")


# A6 — empty services list is valid
def test_a6_empty_services_allowed(fake_home):
    bootstrap_user_dir()
    _write_yaml(fake_home / "services.yaml", {"version": 1, "services": []})

    cfg = load_config()
    assert cfg.services == []


# A7 — missing icon resolves to None
def test_a7_missing_icon_returns_none(fake_home):
    bootstrap_user_dir()
    assert resolve_icon("does-not-exist.svg") is None


# A8 — absolute and traversal icon paths are refused (security hardening)
def test_a8_absolute_icon_path_rejected_by_resolve(tmp_path, fake_home):
    icon = tmp_path / "my-icon.svg"
    icon.write_text("<svg/>")
    # resolve_icon never accepts absolute paths anymore.
    assert resolve_icon(str(icon)) is None


def test_a8_traversal_icon_rejected(fake_home):
    bootstrap_user_dir()
    assert resolve_icon("../../etc/passwd") is None


def test_a8_absolute_icon_in_service_rejected():
    with pytest.raises(ValidationError):
        Service(id="a", name="A", url="http://x", icon="/tmp/evil.svg")


def test_a8_traversal_icon_in_service_rejected():
    with pytest.raises(ValidationError):
        Service(id="a", name="A", url="http://x", icon="../../etc/passwd")


# A9 — window defaults when omitted
def test_a9_window_defaults():
    cfg = AgentOpsConfig()
    assert cfg.window.width == 1400
    assert cfg.window.height == 900
    assert cfg.window.min_width == 900
    assert cfg.window.min_height == 600


def test_a9_window_defaults_from_yaml(fake_home):
    bootstrap_user_dir()
    _write_yaml(
        fake_home / "services.yaml",
        {"version": 1, "services": [{"id": "x", "name": "X", "url": "http://x"}]},
    )
    cfg = load_config()
    assert cfg.window.width == 1400


def test_a9_window_extreme_values_rejected():
    with pytest.raises(ValidationError):
        AgentOpsConfig(window={"width": 50, "height": 900})
    with pytest.raises(ValidationError):
        AgentOpsConfig(window={"width": 20000, "height": 900})


# ---- URL scheme hardening -----------------------------------------------

@pytest.mark.parametrize(
    "bad_url",
    [
        "javascript:alert(1)",
        "file:///etc/passwd",
        "data:text/html,<script>",
        "ftp://example.com",
        "   ",
        "http://",
    ],
)
def test_bad_url_schemes_rejected(bad_url):
    with pytest.raises(ValidationError):
        Service(id="a", name="A", url=bad_url)


@pytest.mark.parametrize("good_url", ["http://localhost:3000", "https://example.com/x"])
def test_good_urls_accepted(good_url):
    svc = Service(id="a", name="A", url=good_url)
    assert svc.url == good_url


# ---- save_config --------------------------------------------------------

def test_save_config_roundtrip(fake_home):
    bootstrap_user_dir()
    cfg = AgentOpsConfig(
        services=[Service(id="a", name="A", url="http://a", default=True)]
    )
    save_config(cfg)

    loaded = load_config()
    assert [s.id for s in loaded.services] == ["a"]
    assert loaded.services[0].default is True


def test_save_config_creates_backup(fake_home):
    bootstrap_user_dir()
    cfg1 = AgentOpsConfig(services=[Service(id="a", name="A", url="http://a")])
    save_config(cfg1)

    cfg2 = AgentOpsConfig(services=[Service(id="b", name="B", url="http://b")])
    save_config(cfg2)

    backup = (fake_home / "services.yaml.bak")
    assert backup.exists()
    assert "id: a" in backup.read_text()


def test_save_config_atomic_on_failure(fake_home, monkeypatch):
    bootstrap_user_dir()
    cfg = AgentOpsConfig(services=[Service(id="a", name="A", url="http://a")])
    save_config(cfg)
    original = (fake_home / "services.yaml").read_text()

    import os as os_mod

    def boom(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(os_mod, "replace", boom)

    cfg2 = AgentOpsConfig(services=[Service(id="b", name="B", url="http://b")])
    with pytest.raises(OSError):
        save_config(cfg2)

    assert (fake_home / "services.yaml").read_text() == original


# E2 — corrupt state.json is tolerated by JsApi.get_last_service
def test_e2_corrupt_state_returns_none(fake_home, monkeypatch):
    from agentops import app as app_mod

    monkeypatch.setattr(app_mod, "STATE_FILE", fake_home / "state.json")
    fake_home.mkdir(exist_ok=True)
    (fake_home / "state.json").write_text("{ not valid json")

    api = app_mod.JsApi(AgentOpsConfig())
    assert api.get_last_service() is None


def test_e2_state_roundtrip(fake_home, monkeypatch):
    from agentops import app as app_mod

    monkeypatch.setattr(app_mod, "STATE_FILE", fake_home / "state.json")
    api = app_mod.JsApi(AgentOpsConfig())

    api.select_service("mission-control")
    assert api.get_last_service() == "mission-control"

    api.select_service("n8n")
    assert api.get_last_service() == "n8n"
    assert json.loads((fake_home / "state.json").read_text()) == {"last_service": "n8n"}


# ---- open_in_browser scheme filter --------------------------------------

def test_open_in_browser_rejects_bad_schemes(monkeypatch):
    from agentops import app as app_mod

    calls = []
    monkeypatch.setattr(app_mod.webbrowser, "open", lambda url: calls.append(url))
    api = app_mod.JsApi(AgentOpsConfig())

    api.open_in_browser("javascript:alert(1)")
    api.open_in_browser("file:///etc/passwd")
    api.open_in_browser("http://localhost:3000")
    assert calls == ["http://localhost:3000"]


# A2b — an unedited icon from an older release is refreshed; an edited one is kept
def test_a2b_outdated_bundled_icon_refreshed(fake_home):
    old_default = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24">\n'
        '  <rect x="2" y="2" width="20" height="20" rx="5" fill="#007aff"/>\n'
        '  <circle cx="12" cy="12" r="4.5" fill="#fff"/>\n'
        "</svg>\n"
    )
    icons = fake_home / "icons"
    icons.mkdir(parents=True)
    (icons / "default.svg").write_text(old_default)
    (icons / "mission-control.svg").write_text("<svg>my own</svg>")

    bootstrap_user_dir()

    bundled = paths_mod.default("icons") / "default.svg"
    assert (icons / "default.svg").read_bytes() == bundled.read_bytes()
    assert (icons / "mission-control.svg").read_text() == "<svg>my own</svg>"


# A2c — a service's repo icon wins over its configured icon file
def test_a2c_repo_icon_wins(fake_home, tmp_path):
    from agentops.config import service_icon

    bootstrap_user_dir()
    repo = tmp_path / "my-tool"
    repo.mkdir()
    svc = Service(id="my-tool", name="My Tool", url="http://localhost:1", icon="default.svg", repo=str(repo))

    assert service_icon(svc) == fake_home / "icons" / "default.svg"

    (repo / "agentops-icon.svg").write_text("<svg/>")
    assert service_icon(svc) == repo / "agentops-icon.svg"


# A2d — repo must be absolute; a non-SVG repo icon is ignored
def test_a2d_repo_validation(fake_home, tmp_path):
    from agentops.config import service_icon

    with pytest.raises(ValidationError, match="absolute"):
        Service(id="x", name="X", url="http://localhost:1", repo="relative/path")
    assert Service(id="x", name="X", url="http://localhost:1", repo="~/x").repo == "~/x"

    (tmp_path / "agentops-icon.svg").write_bytes(b"\x89PNG\r\n\x1a\n")
    svc = Service(id="x", name="X", url="http://localhost:1", repo=str(tmp_path))
    assert service_icon(svc) is None
