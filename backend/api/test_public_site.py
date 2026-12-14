from datetime import timedelta

from django.test import RequestFactory, TestCase
from django.utils import timezone

from api.cv_public_html_views import cv_public_shell_view
from api.models import CVData, CVLinkPolicy, UserProfile


class PublicSiteLinkTests(TestCase):
    def setUp(self):
        self.profile = UserProfile.objects.create_user(
            email="links@test.it",
            password="TestPass123!",
            first_name="Lin",
            last_name="Ks",
        )

    def test_public_url_points_at_the_react_site(self):
        cv = CVData.objects.create(
            user=self.profile,
            raw_json={"name": "Ada Lovelace"},
            is_published=True,
            slug="ada-lovelace",
        )
        policy = CVLinkPolicy.objects.create(
            cv=cv,
            visibility="public_with_expiry",
            expires_at=timezone.now() + timedelta(days=30),
        )
        self.assertEqual(policy.get_public_url("https://nordevit.it"), "https://nordevit.it/u/ada-lovelace")

    def test_private_url_keeps_the_token_on_the_react_site(self):
        cv = CVData.objects.create(
            user=self.profile,
            raw_json={},
            is_published=True,
            slug="ada-private",
        )
        policy = CVLinkPolicy.objects.create(cv=cv, visibility="private_tokenized", access_token="tk_secret")
        self.assertEqual(
            policy.get_public_url("https://nordevit.it"),
            "https://nordevit.it/u/ada-private?token=tk_secret",
        )

    def test_sitemap_lists_public_cvs_and_skips_private_ones(self):
        CVData.objects.create(
            user=self.profile,
            raw_json={"name": "Ada Lovelace"},
            is_published=True,
            slug="ada-public",
        )
        private = CVData.objects.create(
            user=self.profile,
            raw_json={},
            is_published=True,
            slug="ada-hidden",
        )
        CVLinkPolicy.objects.create(cv=private, visibility="private_tokenized", access_token="tk_hidden")

        robots = self.client.get("/robots.txt")
        sitemap = self.client.get("/sitemap.xml")

        self.assertEqual(robots.status_code, 200)
        self.assertIn(b"Sitemap:", robots.content)
        self.assertIn(b"Disallow: /it/dashboard", robots.content)
        self.assertContains(sitemap, "/u/ada-public")
        self.assertNotContains(sitemap, "ada-hidden")
        self.assertContains(sitemap, "/it/pricing")

    def test_published_shell_mounts_the_react_site(self):
        CVData.objects.create(
            user=self.profile,
            raw_json={"name": "Ada Lovelace", "presentation": "Matematica"},
            is_published=True,
            slug="ada-shell",
        )
        request = RequestFactory().get("/u/ada-shell/")
        response = cv_public_shell_view(request, "ada-shell")
        self.assertEqual(response.status_code, 200)
        body = response.content.decode()
        self.assertIn('id="root"', body)
        self.assertIn("Ada Lovelace", body)
        self.assertIn('name="robots" content="index,follow"', body)
