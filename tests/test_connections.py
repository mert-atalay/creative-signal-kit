"""Connection checks never need a real secret, service, ad, or design."""

import io
import json
import os
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from tools import check_connections as check

ENV = {
    "GEMINI_API_KEY": "fictional-gemini",
    "META_AD_ID": "98765123",
    "META_ACCESS_TOKEN": "fictional-meta",
    "META_API_VERSION": "v99.0",
    "CANVA_ACCESS_TOKEN": "fictional-canva",
}
ACCOUNT = "67890123"
MODEL = "test-vision"
METHODS = {"name": "models/" + MODEL, "supportedGenerationMethods": ["generateContent"]}
AD = {"data": [{"ad_id": ENV["META_AD_ID"], "account_id": ACCOUNT}]}
INFO = {"id": "act_" + ACCOUNT, "currency": "USD", "timezone_name": "Etc/UTC"}
TEAM = {"team_user": {"user_id": "fake-user", "team_id": "fake-team"}}
PRIVATE = [ENV[k] for k in ENV if k != "META_API_VERSION"] + [
    ACCOUNT,
    "fake-user",
    "fake-team",
    "private-error",
    "secret-site",
]


def reply(body, status=200):
    response = Mock(status=status)
    response.read.return_value = (
        body if isinstance(body, bytes) else json.dumps(body).encode()
    )
    return response


class ConnectionTests(TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, ENV, clear=True))
        self.https = self.enterContext(
            patch.object(check.http.client, "HTTPSConnection")
        )
        self.conn = self.https.return_value

    def cli(self, args, *responses, code=0):
        self.https.reset_mock()
        self.conn.getresponse.side_effect = responses
        output = io.StringIO()
        with redirect_stdout(output), redirect_stderr(output):
            try:
                result = check.main(args)
            except SystemExit as exc:
                result = exc.code
        content = output.getvalue()
        self.assertEqual(result, code)
        for value in PRIVATE:
            self.assertNotIn(value, content)
        if code == 2:
            self.https.assert_not_called()
            return
        data = json.loads(content)
        self.assertEqual(data["allow_read"], "--allow-read" in args)
        if "--allow-read" not in args:
            self.https.assert_not_called()
        self.assertEqual(self.https.call_count, self.conn.close.call_count)
        return data["checks"]

    def assert_transport(self, host, paths, headers):
        self.assertEqual(self.https.call_count, len(paths))
        self.assertEqual(self.conn.request.call_count, len(paths))
        for h, r, path in zip(
            self.https.call_args_list,
            self.conn.request.call_args_list,
            paths,
            strict=True,
        ):
            self.assertEqual(h.args, (host,))
            self.assertEqual(r.args, ("GET", path))
            self.assertEqual(
                r.kwargs, {"headers": {"Accept": "application/json", **headers}}
            )
            self.assertLessEqual(h.kwargs["timeout"], 30)

    def test_offline_overview_never_contacts_providers(self):
        self.assertEqual(self.cli([])[-1]["status"], "files_present")
        for p in ("gemini", "meta", "canva"):
            self.assertEqual(self.cli([p])[0]["status"], "configured")
        os.environ.clear()
        self.assertEqual(
            [r["status"] for r in self.cli([])], ["needs_setup"] * 3 + ["files_present"]
        )
        for p in ("gemini", "meta", "canva"):
            args = [p, "--allow-read"] + (["--model", MODEL] if p == "gemini" else [])
            self.assertEqual(self.cli(args, code=1)[0]["status"], "needs_setup")
            self.https.assert_not_called()

    def test_bad_parameters_never_echo_unknown_values_or_contact_a_provider(self):
        for args in [
            ["--allow-read"],
            ["gemini", "--allow-read"],
            ["gemini", "--model", "../secret-site", "--allow-read"],
            ["gemini", "--model", MODEL, "--allow-r"],
            ["meta", "--allow-read", "--token", ENV["META_ACCESS_TOKEN"]],
            ["figma", "--allow-read"],
            ["canva", "--model", "anything", "--allow-read"],
            [ENV["CANVA_ACCESS_TOKEN"]],
        ]:
            self.cli(args, code=2)
        for key, val in [
            ("META_ACCESS_TOKEN", "bad\r\nAuthorization: unknown"),
            ("META_API_VERSION", "v99.0/../../"),
            ("META_AD_ID", "../private-error"),
        ]:
            with patch.dict(os.environ, {key: val}):
                self.cli(["meta", "--allow-read"], code=1)
                self.https.assert_not_called()
        self.cli(["gemini", "--model", ENV["GEMINI_API_KEY"], "--allow-read"], code=1)
        self.https.assert_not_called()

    def test_gemini_checks_requested_model_and_method_without_generation(self):
        args = ["gemini", "--model", MODEL, "--allow-read"]
        for model in (
            METHODS,
            {**METHODS, "name": "models/test-vision-001", "baseModelId": MODEL},
        ):
            self.assertEqual(self.cli(args, reply(model))[0]["status"], "read_verified")
            self.assert_transport(
                "generativelanguage.googleapis.com",
                ["/v1beta/models/" + MODEL],
                {"x-goog-api-key": ENV["GEMINI_API_KEY"]},
            )
        for data in [
            {"name": METHODS["name"]},
            {**METHODS, "name": "models/other-model"},
            {**METHODS, "supportedGenerationMethods": ["embedContent"]},
            {**METHODS, "supportedGenerationMethods": "generateContent"},
        ]:
            self.cli(args, reply(data), code=1)

    def test_rejected_gemini_key_names_the_setting_and_discards_error_text(self):
        error = {"message": "private-error", "details": [{"reason": "API_KEY_INVALID"}]}
        args = ["gemini", "--model", MODEL, "--allow-read"]
        result = self.cli(args, reply({"error": error}, 400), code=1)
        self.assertIn("GEMINI_API_KEY", result[0]["detail"])
        self.assertNotIn("private-error", str(result))

    def test_meta_reads_only_an_id_pair_then_bound_account_metadata(self):
        checks = self.cli(["meta", "--allow-read"], reply(AD), reply(INFO))
        self.assertEqual(checks[0]["status"], "read_verified")
        self.assert_transport(
            "graph.facebook.com",
            [
                "/v99.0/98765123/insights?fields=ad_id,account_id&level=ad&limit=1",
                "/v99.0/act_67890123?fields=id,currency,timezone_name",
            ],
            {"Authorization": "Bearer " + ENV["META_ACCESS_TOKEN"]},
        )

    def test_meta_requires_matching_real_rows_and_account(self):
        args = ["meta", "--allow-read"]
        for rows in [
            [],
            [None],
            [{"ad_id": "other", "account_id": ACCOUNT}],
            [{"ad_id": ENV["META_AD_ID"], "account_id": "../secret-site"}],
        ]:
            self.cli(args, reply({"data": rows}), code=1)
            self.assertEqual(self.https.call_count, 1)
        for info in [
            {**INFO, "id": "act_999"},
            {**INFO, "currency": ""},
            {**INFO, "timezone_name": None},
        ]:
            self.cli(args, reply(AD), reply(info), code=1)

    def test_canva_user_token_only(self):
        args = ["canva", "--allow-read"]
        self.assertEqual(self.cli(args, reply(TEAM))[0]["status"], "read_verified")
        self.assert_transport(
            "api.canva.com",
            ["/rest/v1/users/me"],
            {"Authorization": "Bearer " + ENV["CANVA_ACCESS_TOKEN"]},
        )
        for data in [
            None,
            {},
            {"team_user": {"user_id": "fake-user"}},
            {**TEAM, "error": "private-error"},
        ]:
            self.cli(args, reply(data), code=1)

    def test_errors_redirects_malformed_and_oversized_replies_stop_safely(self):
        for res in [
            reply({"next": "https://secret-site"}, 302),
            reply({"detail": "private-error"}, 403),
            reply({"detail": "private-error"}, 429),
            reply(b"private-error"),
            reply(b"x" * (check.MAX_BYTES + 1)),
            OSError("private-error"),
            check.http.client.HTTPException("private-error"),
        ]:
            result = self.cli(["canva", "--allow-read"], res, code=1)
            self.assertEqual(result[0]["status"], "unconfirmed")
            self.assertEqual(self.https.call_count, 1)
            self.assertEqual(self.conn.request.call_count, 1)

    def test_local_figma_checks_manifest_and_bundle_without_execution(self):
        with TemporaryDirectory() as tmp, patch.object(check, "FIGMA", Path(tmp)):
            self.cli(["figma"], code=1)
            for part in ("code.js", "ui.html", "manifest.json"):
                (Path(tmp) / part).write_text("private-error")
            self.cli(["figma"], code=1)
            broken = {
                "main": "code.js",
                "ui": "ui.html",
                "editorType": ["figma"],
                "networkAccess": {"allowedDomains": ["https://secret-site"]},
            }
            (Path(tmp) / "manifest.json").write_text(json.dumps(broken))
            self.cli(["figma"], code=1)
