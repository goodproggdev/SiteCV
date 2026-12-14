"""POST /api/v1/translate/ — testi verso Google Translation API, senza esporre la chiave."""

from rest_framework.decorators import api_view, authentication_classes, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from api.services.google_translate import MAX_ITEMS, TranslateError, translate_texts

ALLOWED_LANGS = {"it", "en", "de", "fr", "es"}


class TranslateThrottle(ScopedRateThrottle):
    scope = "translate"


def _lang(value) -> str:
    return str(value or "").split("-")[0].strip().lower()


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([TranslateThrottle])
def translate_view(request):
    target = _lang(request.data.get("target"))
    source_raw = request.data.get("source")
    source = _lang(source_raw) if source_raw else None
    texts = request.data.get("q")

    if target not in ALLOWED_LANGS:
        return Response({"detail": "Lingua di destinazione non supportata."}, status=400)
    if source and source not in ALLOWED_LANGS:
        return Response({"detail": "Lingua di origine non supportata."}, status=400)
    if isinstance(texts, str):
        texts = [texts]
    if not isinstance(texts, list) or not texts or len(texts) > MAX_ITEMS:
        return Response({"detail": "Invia da 1 a 40 testi."}, status=400)

    cleaned: list[str] = []
    for item in texts:
        if not isinstance(item, str):
            return Response({"detail": "Ogni testo deve essere una stringa."}, status=400)
        cleaned.append(item)

    try:
        result = translate_texts(cleaned, target, source)
    except TranslateError:
        return Response({"detail": "Traduzione non disponibile."}, status=502)
    return Response(result)
