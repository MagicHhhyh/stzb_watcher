import unittest
from types import SimpleNamespace
from unittest.mock import patch

import api_server


class DashboardHudApiTest(unittest.TestCase):
    def test_capture_failure_is_visible_even_when_writer_has_no_errors(self):
        capture = SimpleNamespace(get_capture_health=lambda: {
            'state': 'stopped', 'lastPacketAt': 123, 'restarts': 1,
            'callbackErrors': 0, 'lastError': 'socket closed'})
        with patch.dict('sys.modules', {'scrapy_v2': capture}), patch.object(api_server, '_writer') as writer:
            writer.stats = {'errors': 0}
            body = api_server.app.test_client().get('/api/hud/health').get_json()
        self.assertEqual(body['components']['writer']['status'], 'live')
        self.assertEqual(body['components']['capture']['status'], 'degraded')
        self.assertEqual(body['overall'], 'degraded')

    def test_hud_health_reports_optional_components_without_500(self):
        with patch.object(api_server, "_writer") as writer:
            writer.stats = {"errors": 2, "battles": 3}
            response = api_server.app.test_client().get("/api/hud/health")

        self.assertEqual(200, response.status_code)
        body = response.get_json()
        self.assertTrue(body["ok"])
        self.assertEqual("degraded", body["overall"])
        self.assertIn("backend", body["components"])
        self.assertIn("writer", body["components"])
        self.assertIn("battleEngine", body["components"])
        self.assertIn("portraits", body["components"])

    def test_hud_health_degrades_when_optional_manifest_is_missing(self):
        with patch("api_server.os.path.isfile", return_value=False):
            response = api_server.app.test_client().get("/api/hud/health")

        self.assertEqual(200, response.status_code)
        self.assertEqual(
            "unknown",
            response.get_json()["components"]["portraits"]["status"],
        )


if __name__ == "__main__":
    unittest.main()
