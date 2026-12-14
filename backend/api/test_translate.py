import json
from unittest.mock import patch

from django.test import override_settings
from rest_framework.test import APITestCase


class GoogleTranslateApiTests(APITestCase):
    def test_passthrough_without_api_key(self):
        with override_settings(GOOGLE_TRANSLATE_API_KEY=""):
            response = self.client.post(
                "/api/v1/translate/",
                {"q": ["Ciao mondo"], "target": "en", "source": "it"},
                format="json",
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["provider"], "passthrough")
        self.assertEqual(response.data["translations"], ["Ciao mondo"])

    @override_settings(GOOGLE_TRANSLATE_API_KEY="test-key-not-a-secret")
    @patch("api.services.google_translate.urllib.request.urlopen")
    def test_calls_google_and_hides_the_key(self, urlopen):
        payload = json.dumps({"data": {"translations": [{"translatedText": "Hello world"}]}}).encode()
        urlopen.return_value.__enter__.return_value.read.return_value = payload

        response = self.client.post(
            "/api/v1/translate/",
            {"q": ["Ciao mondo"], "target": "en", "source": "it"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["provider"], "google")
        self.assertEqual(response.data["translations"], ["Hello world"])
        self.assertNotIn("test-key-not-a-secret", response.content.decode())
        request = urlopen.call_args[0][0]
        self.assertIn("translation.googleapis.com", request.full_url)

    def test_rejects_unknown_target_language(self):
        response = self.client.post(
            "/api/v1/translate/",
            {"q": ["Ciao"], "target": "xx"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_anonymous_access_is_allowed(self):
        response = self.client.post(
            "/api/v1/translate/",
            {"q": ["Ciao"], "target": "it"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
