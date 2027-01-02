"""Synthetic canaries at the existing logging and request observation boundaries."""
import io
import logging
from unittest.mock import patch

from django.http import HttpResponse
from django.test import RequestFactory, SimpleTestCase, override_settings
from django.urls import resolve

from core.error_views import error_500
from core.logging_filters import SensitiveDataFilter, redact_sensitive_text
from core.web.performance import PerformanceEnvelopeMiddleware
from core.web.request_context import get_request_context
from discovery.intent import resolve_discovery_intent
from discovery.telemetry import record_search


class ObservabilityPrivacyTests(SimpleTestCase):
    def test_real_password_reset_route_and_serialized_token_redaction(self):
        payload = ('GET /account/password/reset/M25-private-uid/M25-private-token/ '
                   '{"token":"M25-private-json-token", "password": "M25 private password"} '
                   'Authorization: Bearer M25-private-bearer')
        redacted = redact_sensitive_text(payload)
        for canary in ("M25-private-uid", "M25-private-token", "M25-private-json-token",
                       "M25 private password", "M25-private-bearer"):
            self.assertNotIn(canary, redacted)
        self.assertIn("[redacted]", redacted)

    def test_configured_filter_does_not_reemit_exception_and_stack_payload(self):
        stream = io.StringIO()
        handler = logging.StreamHandler(stream)
        handler.addFilter(SensitiveDataFilter())
        handler.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
        logger = logging.Logger("synthetic.m25")
        logger.addHandler(handler)
        canary = "M25-user@example.invalid private conversation https://example.invalid/private/token"
        try:
            raise ValueError(canary)
        except ValueError:
            logger.exception("owner failed", stack_info=True)
        output = stream.getvalue()
        self.assertNotIn(canary, output)
        self.assertNotIn("M25-user@example.invalid", output)
        self.assertIn("owner failed", output)
        self.assertIn("ValueError", output)
        self.assertIn("test_configured_filter_does_not_reemit_exception_and_stack_payload", output)

    def test_500_handler_correlates_without_raw_path_or_query(self):
        path = "/account/password/reset/M25-path-uid/M25-path-token/"
        request = RequestFactory().get(path + "?q=M25-private-query")
        request.resolver_match = resolve(path)
        with patch("core.error_views.render", return_value=HttpResponse(status=500)) as render:
            with self.assertLogs("core.error_views", level="ERROR") as logs:
                self.assertEqual(error_500(request).status_code, 500)
        output = "\n".join(logs.output)
        self.assertNotIn("M25-path-uid", output)
        self.assertNotIn("M25-path-token", output)
        self.assertNotIn("M25-private-query", output)
        incident = render.call_args.args[2]["incident_id"]
        self.assertIn(incident, output)
        self.assertIn("password-reset-confirm", output)

    @override_settings(MAKOLO_PERFORMANCE_LOGGING=True)
    def test_opt_in_performance_envelope_does_not_log_client_id_method_or_payload(self):
        req = RequestFactory().generic("M25-private-method", "/me/ongoing/?q=M25-private-query",
            data=b"M25-private-body", content_type="text/plain", HTTP_X_REQUEST_ID="M25-private-token",
            HTTP_AUTHORIZATION="Bearer M25-private-auth")
        req.resolver_match = resolve("/me/ongoing/")
        response = HttpResponse("M25-private-response")
        with self.assertLogs("makolo.performance", level="INFO") as logs:
            self.assertIs(PerformanceEnvelopeMiddleware(lambda _: response)(req), response)
        output = "\n".join(logs.output)
        for value in ("M25-PRIVATE-METHOD", "M25-private-method", "M25-private-query", "M25-private-body", "M25-private-token",
                      "M25-private-auth", "M25-private-response"):
            self.assertNotIn(value, output)
        self.assertIn("route=core:participant-ongoing", output)
        self.assertIn("method=OTHER", output)
        self.assertIn("sql_queries=0", output)
        self.assertIn("request_id=" + get_request_context(req).request_id, output)
        self.assertRegex(get_request_context(req).request_id, r"^[0-9a-f]{32}$")

    @override_settings(MAKOLO_PERFORMANCE_LOGGING=False)
    def test_disabled_observability_is_noop(self):
        request = RequestFactory().get("/me/ongoing/?q=M25-private-query")
        response = HttpResponse("M25-private-response")
        with patch("core.web.performance.connection.execute_wrapper", side_effect=AssertionError("must not collect")):
            with patch("core.web.performance.logger") as sink:
                self.assertIs(PerformanceEnvelopeMiddleware(lambda _: response)(request), response)
                self.assertEqual(sink.mock_calls, [])
        self.assertFalse(hasattr(request, "makolo"))

    def test_discovery_observation_does_not_emit_raw_invalid_vertical(self):
        intent = resolve_discovery_intent({"vertical": "M25-user@example.invalid", "q": "M25 private query"})
        with self.assertLogs("makolo.discovery", level="INFO") as logs:
            record_search(result_count=0, constraint_count=len(intent.constraints), vertical=intent.vertical,
                          had_query=True, correction_key="M25-private-correction")
        record = logs.records[0]
        self.assertNotIn("m25-user@example.invalid", repr(record.__dict__))
        self.assertNotIn("M25 private query", repr(record.__dict__))
        self.assertNotIn("M25-private-correction", repr(record.__dict__))
        self.assertEqual(record.vertical, "")
        self.assertTrue(record.had_query)
        with self.assertLogs("makolo.discovery", level="INFO") as valid:
            record_search(result_count=2, constraint_count=1, vertical="event")
        self.assertEqual(valid.records[0].vertical, "event")
