"""Setup boundaries for csiapps.quarto."""

import asyncio
import json

import pytest

pytest.importorskip("shiny", reason="csiapps[quarto] not installed")

from csiapps import quarto  # noqa: E402


def test_quarto_setup_requires_active_session(monkeypatch):
    monkeypatch.setattr(quarto, "_get_current_session", lambda: None)
    with pytest.raises(RuntimeError, match="active Shiny session"):
        quarto.quarto_setup()


def test_quarto_setup_is_a_noop_during_quarto_render(monkeypatch):
    monkeypatch.setattr(quarto, "_get_current_session", lambda: None)
    monkeypatch.setenv("QUARTO_DOCUMENT_PATH", ".")
    assert quarto.quarto_setup() is None


def test_quarto_setup_reveals_sandbox_without_a_token(monkeypatch, tmp_path):
    body = tmp_path / "body.html"
    body.write_text("<main>Local sandbox report</main>", encoding="utf-8")
    sent = []

    class Value:
        def __init__(self, value):
            self.value = value

        def __call__(self):
            return self.value

        def set(self, value):
            self.value = value

    class Session:
        async def send_custom_message(self, name, payload):
            sent.append((name, payload))

    session = Session()
    monkeypatch.setattr(quarto, "_get_current_session", lambda: session)
    monkeypatch.setattr(quarto.reactive, "value", Value)
    monkeypatch.setattr(quarto.reactive, "effect", lambda fn: (asyncio.run(fn()), fn)[1])

    def fake_wrapper(initialize, sandbox, pause_on_logout):
        assert pause_on_logout is True
        return lambda input, output, current: initialize(input, output, current)

    monkeypatch.setattr(
        quarto,
        "server_wrapper",
        fake_wrapper,
    )
    monkeypatch.setattr(
        quarto.client,
        "token_ready",
        lambda: pytest.fail("sandbox must not request a CSI token"),
    )

    quarto.quarto_setup(
        protected_body=body,
        config_file=tmp_path / "missing.json",
        sandbox=True,
    )

    assert sent == [
        (
            "csiapps_quarto_init",
            {"body": "<main>Local sandbox report</main>", "title": None},
        )
    ]


@pytest.mark.parametrize(
    ("schema", "legacy", "deployment", "expected"),
    [
        (1, "csiontario", None, "csiontario"),
        (1, "csiontario", "typo", "csiontario"),
        (1, "csiontario", "csiontario", "csiontario"),
        (1, "csiontario", "csiatlantic", None),
        (2, "csiontario", "csiatlantic", "csiatlantic"),
        (2, "", "csipacific", "csipacific"),
    ],
)
def test_quarto_resolves_institute_before_auth(
    monkeypatch, tmp_path, schema, legacy, deployment, expected
):
    config_file = tmp_path / "config.json"
    config_file.write_text(json.dumps({"schema_version": schema, "institute": legacy}))
    if deployment is not None:
        monkeypatch.setenv("CSIAPPS_INSTITUTE", deployment)
    sent = []
    auth_hosts = []

    class Session:
        async def send_custom_message(self, name, payload):
            sent.append((name, payload))

    monkeypatch.setattr(quarto, "_get_current_session", lambda: Session())

    def run_effect(*, priority):
        assert priority > 0

        def register(effect):
            asyncio.run(effect())
            return effect

        return register

    monkeypatch.setattr(quarto.reactive, "effect", run_effect)

    def start_auth(*args, **kwargs):
        auth_hosts.append(quarto.config.site_url())
        return lambda *args: None

    monkeypatch.setattr(quarto, "server_wrapper", start_auth)

    if expected is None:
        with pytest.raises(ValueError, match="rendered Quarto branding"):
            quarto.quarto_setup(config_file=config_file)
        assert not auth_hosts
        assert not sent
        return

    quarto.quarto_setup(config_file=config_file)
    assert auth_hosts == [f"https://apps.{expected}.ca"]
    if schema == 2:
        assert sent == [
            ("csiapps_quarto_brand", {
                "name": quarto.chrome._DISPLAY_NAMES[expected],
                "logo": quarto.chrome._LOGOS[expected],
            })
        ]
    else:
        assert not sent
