"""Ported from tests/testthat/test-sandbox-mode.R (is_sandbox_mode portion) plus
set_institute / URL helpers. make_request routing tests land in phases 3-4.
"""

import pytest

from csiapps import config
from csiapps.config import is_sandbox_mode, set_institute, set_sandbox_mode


def test_sandbox_mode_true_by_default():
    assert is_sandbox_mode() is True


def test_env_disables_sandbox_only_for_literal_production(monkeypatch):
    monkeypatch.setenv("CSIAPPS_ENV", "production")
    assert is_sandbox_mode() is False

    # any other value leaves sandbox on (fail-safe: never route to prod by typo)
    monkeypatch.setenv("CSIAPPS_ENV", "staging")
    assert is_sandbox_mode() is True


def test_override_respected():
    set_sandbox_mode(True)
    assert is_sandbox_mode() is True
    set_sandbox_mode(False)
    assert is_sandbox_mode() is False


def test_env_var_respected(monkeypatch):
    monkeypatch.setenv("CSIAPPS_ENV", "sandbox")
    assert is_sandbox_mode() is True
    monkeypatch.setenv("CSIAPPS_ENV", "production")
    assert is_sandbox_mode() is False


def test_override_takes_precedence_over_env(monkeypatch):
    monkeypatch.setenv("CSIAPPS_ENV", "sandbox")
    set_sandbox_mode(False)
    assert is_sandbox_mode() is False


def test_non_bool_override_is_false():
    # mirrors R: a non-logical csiapps.sandbox option is treated as FALSE
    set_sandbox_mode("yes")
    assert is_sandbox_mode() is False


def test_set_institute_rejects_unknown():
    with pytest.raises(ValueError):
        set_institute("csiquebec")


@pytest.mark.parametrize("institute", ["csipacific", "csiontario", "csiatlantic"])
def test_valid_env_overrides_setter_for_urls_and_branding(monkeypatch, institute):
    from csiapps import chrome

    monkeypatch.setenv("CSIAPPS_INSTITUTE", institute)
    set_institute("csiatlantic" if institute != "csiatlantic" else "csiontario")
    site = f"https://apps.{institute}.ca"
    assert config.get_institute() == institute
    assert config.site_url() == site
    assert config.auth_url() == site + "/o/authorize/"
    assert config.token_url() == site + "/o/token/"
    assert config.userinfo_url() == site + "/api/csiauth/v2/me/"
    assert chrome.institute_name() == {
        "csipacific": "CSI Pacific", "csiontario": "CSI Ontario", "csiatlantic": "CSI Atlantic"
    }[institute]
    assert chrome.logo_src() == chrome._LOGOS[institute]
    expected_icon = chrome.FAVICON if institute == "csiontario" else chrome.logo_src()
    assert chrome.favicon_src() == expected_icon


@pytest.mark.parametrize("value", [None, "", " ", "CSIAtlantic", "csiatlantic ", "unknown"])
def test_missing_valid_institute_prompts_for_environment(monkeypatch, value):
    monkeypatch.setitem(config._state, "institute", None)
    if value is not None:
        monkeypatch.setenv("CSIAPPS_INSTITUTE", value)
    with pytest.raises(ValueError, match="Set CSIAPPS_INSTITUTE"):
        config.site_url()


def test_app_startup_requires_a_valid_institute(monkeypatch):
    from csiapps import check_secrets

    monkeypatch.setitem(config._state, "institute", None)
    with pytest.raises(ValueError, match="Set CSIAPPS_INSTITUTE"):
        check_secrets(sandbox=True)


@pytest.mark.parametrize("value", [None, "", " ", "CSIAtlantic", "csiatlantic ", "unknown"])
def test_absent_or_invalid_environment_preserves_legacy_selection(monkeypatch, value):
    set_institute("csiatlantic")
    if value is not None:
        monkeypatch.setenv("CSIAPPS_INSTITUTE", value)
    assert config.site_url() == "https://apps.csiatlantic.ca"
