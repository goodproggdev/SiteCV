"""
Proxy verso Google Cloud Translation API v2.

La chiave resta sul server (`GOOGLE_TRANSLATE_API_KEY`). Se manca, i testi
tornano invariati (`provider=passthrough`) così l'interfaccia funziona comunque.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings

MAX_ITEMS = 40
MAX_CHARS = 500
GOOGLE_ENDPOINT = "https://translation.googleapis.com/language/translate/v2"


class TranslateError(Exception):
    """Errore di rete o risposta Google, senza dettagli che possano includere la chiave."""


def translate_texts(texts: list[str], target: str, source: str | None = None) -> dict:
    cleaned = [str(item)[:MAX_CHARS] for item in texts[:MAX_ITEMS]]
    api_key = (getattr(settings, "GOOGLE_TRANSLATE_API_KEY", "") or "").strip()
    if not api_key:
        return {"translations": cleaned, "provider": "passthrough", "target": target}

    body: dict = {"q": cleaned, "target": target, "format": "text"}
    if source:
        body["source"] = source
    url = f"{GOOGLE_ENDPOINT}?{urllib.parse.urlencode({'key': api_key})}"
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=8) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, UnicodeError) as exc:
        raise TranslateError("google") from exc

    try:
        translations = [item["translatedText"] for item in payload["data"]["translations"]]
    except (KeyError, TypeError, IndexError) as exc:
        raise TranslateError("google") from exc
    if len(translations) != len(cleaned):
        raise TranslateError("google")
    return {"translations": translations, "provider": "google", "target": target}
