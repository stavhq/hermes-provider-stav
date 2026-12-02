"""Offline tests for the Stav provider profile."""

from __future__ import annotations

import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import stubs  # noqa: E402
from stubs import load_plugin  # noqa: E402

LISTING = [
    {
        "id": "zai-org/glm-5-2",
        "context_length": 1_048_576,
        "stav_supports_thinking": True,
        "stav_surfaces": ["chat", "messages", "responses"],
        "stav_capabilities": {"tool_use": True},
    },
    {
        "id": "mistral-ai/mistral-small-3-2-24b-instruct-2506",
        "stav_context_window": 131_072,
        "stav_supports_thinking": False,
        "stav_surfaces": ["chat"],
        "stav_capabilities": {"tool_use": True},
    },
    {
        "id": "some/embedder",
        "stav_surfaces": ["embeddings"],
    },
    {
        "id": "some/no-tools",
        "stav_surfaces": ["chat"],
        "stav_capabilities": {"tool_use": False},
    },
    {"id": "auto", "stav_surfaces": ["chat"]},
]


class StavTestCase(unittest.TestCase):
    def setUp(self) -> None:
        stubs.SECRETS.clear()
        self.mod, self.profile = load_plugin()
        self.calls: list[tuple[str, str]] = []

        def fake_get_models(base_url, api_key, timeout):
            self.calls.append((base_url, api_key))
            return [dict(e) for e in LISTING]

        patcher = mock.patch.object(self.mod, "_get_models", fake_get_models)
        patcher.start()
        self.addCleanup(patcher.stop)

    def warm(self) -> None:
        # The request-path hooks read the active profile's key.
        stubs.SECRETS["STAV_API_KEY"] = "sk_test"
        self.assertTrue(self.mod._CATALOG.refresh(self.mod.BASE_URL, "sk_test"))


class TestRegistration(StavTestCase):
    def test_profile_fields(self) -> None:
        p = self.profile
        self.assertEqual(p.name, "stav")
        self.assertEqual(p.base_url, "https://api.stav.ai/v1")
        self.assertEqual(p.env_vars, ("STAV_API_KEY", "STAV_BASE_URL"))
        self.assertEqual(p.hostname, "api.stav.ai")
        self.assertEqual(p.fallback_models[0], "auto")

    def test_legacy_profile_registers(self) -> None:
        _, profile = load_plugin(legacy=True)
        self.assertEqual(profile.name, "stav")
        self.assertFalse(hasattr(profile, "hostname"))


class TestModels(StavTestCase):
    def test_fetch_models_filters_to_agent_models_router_first(self) -> None:
        models = self.profile.fetch_models(api_key="sk_test")
        self.assertEqual(
            models,
            [
                "auto",
                "zai-org/glm-5-2",
                "mistral-ai/mistral-small-3-2-24b-instruct-2506",
            ],
        )
        self.assertEqual(self.calls, [("https://api.stav.ai/v1", "sk_test")])

    def test_fetch_models_uses_secret_scope(self) -> None:
        stubs.SECRETS["STAV_API_KEY"] = "sk_scope"
        self.assertIsNotNone(self.profile.fetch_models())
        self.assertEqual(self.calls[0][1], "sk_scope")

    def test_no_key_falls_back(self) -> None:
        self.assertIsNone(self.profile.fetch_models())
        self.assertEqual(self.calls, [])

    def test_listing_failure_falls_back(self) -> None:
        with mock.patch.object(self.mod, "_get_models", lambda *a: None):
            self.assertIsNone(self.profile.fetch_models(api_key="sk_test"))

    def test_listing_is_cached_per_key(self) -> None:
        self.profile.fetch_models(api_key="sk_a")
        self.profile.fetch_models(api_key="sk_a")
        self.profile.fetch_models(api_key="sk_b")
        self.assertEqual([c[1] for c in self.calls], ["sk_a", "sk_b"])

    def test_other_profiles_key_sees_cold_cache(self) -> None:
        self.warm()
        stubs.SECRETS["STAV_API_KEY"] = "sk_other_profile"
        with mock.patch.object(self.mod._Catalog, "_warm") as warm:
            self.assertIsNone(self.profile.get_model_context_length("zai-org/glm-5-2"))
        warm.assert_called_once()


class TestNoRedirect(unittest.TestCase):
    """The listing request carries the key, so it must not follow a redirect."""

    def test_redirect_is_refused_and_key_not_forwarded(self) -> None:
        stubs.SECRETS.clear()
        mod, _ = load_plugin()
        seen: list[str | None] = []

        class Target(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                seen.append(self.headers.get("Authorization"))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"data": [{"id": "x"}]}')

            def log_message(self, *a):
                pass

        target = HTTPServer(("127.0.0.1", 0), Target)
        target_url = f"http://localhost:{target.server_port}/v1/models"

        class Redirector(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                self.send_response(302)
                self.send_header("Location", target_url)
                self.end_headers()

            def log_message(self, *a):
                pass

        origin = HTTPServer(("127.0.0.1", 0), Redirector)
        for srv in (target, origin):
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            self.addCleanup(srv.shutdown)

        result = mod._get_models(
            f"http://127.0.0.1:{origin.server_port}/v1", "sk_secret", 5
        )
        self.assertIsNone(result)
        self.assertEqual(seen, [])


class TestReasoning(StavTestCase):
    def test_cold_cache_sends_nothing(self) -> None:
        stubs.SECRETS["STAV_API_KEY"] = "sk_test"
        with mock.patch.object(self.mod._Catalog, "_warm") as warm:
            body, extra = self.profile.build_api_kwargs_extras(
                reasoning_config={"effort": "high"}, model="zai-org/glm-5-2"
            )
        warm.assert_called_once()
        self.assertEqual((body, extra), ({}, {}))
        self.assertIsNone(self.profile.supported_reasoning_efforts("zai-org/glm-5-2"))

    def test_reasoning_model_gets_effort(self) -> None:
        self.warm()
        _, extra = self.profile.build_api_kwargs_extras(
            reasoning_config={"effort": "high"}, model="zai-org/glm-5-2"
        )
        self.assertEqual(extra, {"reasoning_effort": "high"})

    def test_ultra_maps_to_max_and_disabled_to_none(self) -> None:
        self.warm()
        _, extra = self.profile.build_api_kwargs_extras(
            reasoning_config={"effort": "ultra"}, model="zai-org/glm-5-2"
        )
        self.assertEqual(extra, {"reasoning_effort": "max"})
        _, extra = self.profile.build_api_kwargs_extras(
            reasoning_config={"enabled": False}, model="zai-org/glm-5-2"
        )
        self.assertEqual(extra, {"reasoning_effort": "none"})

    def test_non_reasoning_model_gets_nothing(self) -> None:
        self.warm()
        model = "mistral-ai/mistral-small-3-2-24b-instruct-2506"
        _, extra = self.profile.build_api_kwargs_extras(
            reasoning_config={"effort": "high"}, model=model
        )
        self.assertEqual(extra, {})
        self.assertEqual(self.profile.supported_reasoning_efforts(model), ())

    def test_no_default_level(self) -> None:
        self.assertIsNone(self.profile.default_reasoning_config("zai-org/glm-5-2"))


class TestContext(StavTestCase):
    def test_context_length_and_fallback_field(self) -> None:
        self.warm()
        self.assertEqual(
            self.profile.get_model_context_length("zai-org/glm-5-2"), 1_048_576
        )
        self.assertEqual(
            self.profile.get_model_context_length(
                "mistral-ai/mistral-small-3-2-24b-instruct-2506"
            ),
            131_072,
        )
        self.assertIsNone(self.profile.get_model_context_length("auto"))


if __name__ == "__main__":
    unittest.main()
