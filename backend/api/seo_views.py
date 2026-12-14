"""robots.txt e sitemap.xml sull'host reale, così Google indicizza il dominio che sta crawlando."""

from __future__ import annotations

from html import escape

from django.http import HttpResponse
from django.utils import timezone

from api.models import CVData

MARKETING_PATHS = (
    "/it",
    "/en",
    "/it/pricing",
    "/en/pricing",
    "/it/privacy",
    "/en/privacy",
    "/it/terms",
    "/en/terms",
)

PRIVATE_PREFIXES = (
    "/api/",
    "/auth/",
    "/admin/",
    "/it/dashboard",
    "/en/dashboard",
    "/it/settings",
    "/en/settings",
    "/it/builder",
    "/en/builder",
    "/it/forgot-password",
    "/en/forgot-password",
    "/it/reset-password",
    "/en/reset-password",
    "/it/verify-email",
    "/en/verify-email",
    "/it/payment",
    "/en/payment",
)


def robots_txt(request):
    origin = request.build_absolute_uri("/").rstrip("/")
    lines = ["User-agent: *", "Allow: /"]
    lines.extend(f"Disallow: {path}" for path in PRIVATE_PREFIXES)
    lines.append("")
    lines.append(f"Sitemap: {origin}/sitemap.xml")
    lines.append("")
    return HttpResponse("\n".join(lines), content_type="text/plain; charset=utf-8")


def _public_cv_paths():
    now = timezone.now()
    cvs = CVData.objects.filter(is_published=True).select_related("link_policy")
    paths = []
    for cv in cvs:
        if not cv.slug:
            continue
        policy = getattr(cv, "link_policy", None)
        if policy is not None:
            if policy.visibility != "public_with_expiry" or policy.is_revoked:
                continue
            if policy.expires_at and policy.expires_at <= now:
                continue
        paths.append(f"/u/{cv.slug}")
    return paths


def sitemap_xml(request):
    origin = request.build_absolute_uri("/").rstrip("/")
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for path in (*MARKETING_PATHS, *_public_cv_paths()):
        loc = escape(f"{origin}{path}", quote=True)
        parts.append(f"<url><loc>{loc}</loc></url>")
    parts.append("</urlset>")
    return HttpResponse("\n".join(parts), content_type="application/xml; charset=utf-8")
