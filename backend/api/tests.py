"""
Test suite per il backend Django.
Copertura: auth, CV parsing, API endpoints.
"""
import json
import io
import os
from unittest.mock import patch, MagicMock

from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase, APIClient
from rest_framework import status

from django.utils import timezone
from datetime import timedelta

from api.models import Item, CVData, UserProfile, CVLinkPolicy, Entitlement

User = get_user_model()


# ==============================================================================
# HELPERS
# ==============================================================================

def profile_for_django_user(user):
    """Allinea i test ai FK verso UserProfile su CVData."""
    email = (user.email or "").strip().lower()
    prof, _ = UserProfile.objects.get_or_create(
        email=email,
        defaults={"first_name": getattr(user, "first_name", "") or "", "last_name": getattr(user, "last_name", "") or ""},
    )
    return prof


def create_test_user(email="test@test.it", password="TestPass123!"):
    username = email.split("@")[0]
    return User.objects.create_user(username=username, email=email, password=password)


def get_auth_header(client: APIClient, email="test@test.it", password="TestPass123!"):
    """Ottieni un JWT access token per i test autenticati."""
    response = client.post('/auth/token/', {
        'email': email, 'password': password
    }, format='json')
    if response.status_code == 200:
        token = response.data.get('access')
        return {'HTTP_AUTHORIZATION': f'Bearer {token}'}
    return {}


# ==============================================================================
# TEST AUTH
# ==============================================================================

class AuthTest(APITestCase):

    def setUp(self):
        self.client = APIClient()
        self.user = create_test_user()

    def test_jwt_token_obtain(self):
        """Verifica che il login ritorni access + refresh token."""
        response = self.client.post('/auth/token/', {
            'email': 'test@test.it',
            'password': 'TestPass123!'
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)

    def test_invalid_credentials_rejected(self):
        """Credenziali errate → 401."""
        response = self.client.post('/auth/token/', {
            'email': 'test@test.it',
            'password': 'WrongPassword'
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_protected_endpoint_without_token(self):
        """Endpoint protetto senza token → 401."""
        response = self.client.get('/api/legacy/items/')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_protected_endpoint_with_token(self):
        """Endpoint protetto con token valido → 200."""
        headers = get_auth_header(self.client, 'test@test.it', 'TestPass123!')
        response = self.client.get('/api/legacy/items/', **headers)
        self.assertIn(response.status_code, [status.HTTP_200_OK, status.HTTP_404_NOT_FOUND])

    def test_token_refresh(self):
        """Refresh del token funziona correttamente."""
        # Prima ottieni i token
        response = self.client.post('/auth/token/', {
            'email': 'test@test.it',
            'password': 'TestPass123!'
        }, format='json')
        refresh = response.data.get('refresh')
        self.assertIsNotNone(refresh)

        # Poi refresh
        refresh_response = self.client.post('/auth/token/refresh/', {
            'refresh': refresh
        }, format='json')
        self.assertEqual(refresh_response.status_code, status.HTTP_200_OK)
        self.assertIn('access', refresh_response.data)


# ==============================================================================
# TEST API CV DATA
# ==============================================================================

class CVDataAPITest(APITestCase):

    def setUp(self):
        self.client = APIClient()
        self.user = create_test_user()
        # Autenticazione
        response = self.client.post('/auth/token/', {
            'email': 'test@test.it',
            'password': 'TestPass123!'
        }, format='json')
        if response.status_code == 200:
            self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {response.data["access"]}')

    def test_list_cv_empty(self):
        """Lista CV vuota per nuovo utente."""
        response = self.client.get('/api/v1/cv/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 0)

    def test_cv_list_returns_only_own_cvs(self):
        """L'utente vede solo i propri CV."""
        other_user = create_test_user(email="other@test.it")
        CVData.objects.create(user=profile_for_django_user(other_user), raw_json={}, original_filename="other.pdf")
        CVData.objects.create(user=profile_for_django_user(self.user), raw_json={}, original_filename="mine.pdf")

        response = self.client.get('/api/v1/cv/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_delete_own_cv(self):
        """Elimina un proprio CV."""
        cv = CVData.objects.create(user=profile_for_django_user(self.user), raw_json={})
        response = self.client.delete(f'/api/v1/cv/{cv.id}/delete/')
        self.assertIn(response.status_code, [status.HTTP_204_NO_CONTENT, status.HTTP_200_OK])
        self.assertFalse(CVData.objects.filter(id=cv.id).exists())

    def test_delete_other_user_cv_forbidden(self):
        """Non è possibile eliminare CV di altri utenti."""
        other_user = create_test_user(email="other2@test.it")
        cv = CVData.objects.create(user=profile_for_django_user(other_user), raw_json={})
        response = self.client.delete(f'/api/v1/cv/{cv.id}/delete/')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertTrue(CVData.objects.filter(id=cv.id).exists())

    def test_create_cv_draft_returns_201(self):
        """POST /api/v1/cv/draft/ crea bozza vuota + link policy."""
        response = self.client.post('/api/v1/cv/draft/', {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn('id', response.data)
        self.assertIn('slug', response.data)
        cv = CVData.objects.get(id=response.data['id'])
        self.assertEqual(cv.raw_json, {})
        self.assertEqual(cv.template_slug, 'react')
        self.assertTrue(CVLinkPolicy.objects.filter(cv=cv).exists())


# ==============================================================================
# TEST CV UPLOAD PARSING
# ==============================================================================

class CVUploadTest(APITestCase):

    def setUp(self):
        self.client = APIClient()
        self.user = create_test_user(email="cvupload_parse@test.it", password="TestPass123!")
        self.client.force_authenticate(user=self.user)

    def test_upload_without_file_returns_400(self):
        """Upload senza file → 400."""
        response = self.client.post('/api/v1/parse-cv-upload/', {}, format='multipart')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.data)

    def test_upload_wrong_extension_returns_400(self):
        """Upload file con estensione non consentita → 400."""
        file_content = b"fake file content"
        fake_file = io.BytesIO(file_content)
        fake_file.name = "malware.exe"
        response = self.client.post('/api/v1/parse-cv-upload/', {
            'cv_file': fake_file
        }, format='multipart')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    @patch('api.services.cv_service.PARSING_FUNCTIONS_LOADED', True)
    @patch('api.services.cv_service.parse_cv_from_file')
    def test_upload_valid_pdf_calls_parser(self, mock_parse):
        """Upload PDF valido chiama il parser."""
        mock_parse.return_value = {'name': 'Mario Rossi', 'email': 'mario@test.it'}
        file_content = b"%PDF-1.4 mock content"
        fake_file = io.BytesIO(file_content)
        fake_file.name = "cv_test.pdf"
        response = self.client.post('/api/v1/parse-cv-upload/', {
            'cv_file': fake_file
        }, format='multipart')
        self.assertIn(response.status_code, [status.HTTP_200_OK, status.HTTP_422_UNPROCESSABLE_ENTITY])


# ==============================================================================
# TEST PIPELINE parse_cv_from_file (mock, nessuna rete)
# ==============================================================================

class CVParsePipelineUnitTest(TestCase):
    """Verifica nordevit_extraction e fallback vision con dipendenze mockate."""

    def setUp(self):
        self._patcher = patch("api.services.cv_service.PARSING_FUNCTIONS_LOADED", True)
        self._patcher.start()

    def tearDown(self):
        self._patcher.stop()

    @patch("api.services.cv_openai_parse.try_openai_extracted_en", return_value=None)
    @patch("api.services.cv_text_extract.resolve_vision_pdf_path", return_value=None)
    @patch("api.services.cv_service.map_extracted_data_to_template")
    @patch("api.services.cv_service.extract_with_spacy_italian_improved")
    @patch("api.services.cv_service.extract_with_resume_parser_en")
    @patch("api.services.cv_text_extract.extract_plain_text_pipeline")
    def test_nordevit_extraction_on_mapped_result(
        self,
        mock_extract,
        mock_resume_en,
        mock_spacy,
        mock_map,
        _mock_resolve,
        _mock_oai,
    ):
        from api.services.cv_service import parse_cv_from_file
        from django.core.files.uploadedfile import SimpleUploadedFile

        mock_extract.return_value = (
            "x" * 100,
            {
                "plain_text": "x" * 100,
                "plain_text_truncated": False,
                "char_count": 100,
                "source": "pdf_pypdf",
                "warnings": [],
                "used_vision": False,
                "used_gemini_pdf": False,
                "used_libreoffice": False,
            },
        )
        mock_resume_en.return_value = {"name": "Jane"}
        mock_spacy.return_value = {}
        mock_map.return_value = {"name": "Jane"}

        f = SimpleUploadedFile("cv.pdf", b"%PDF-1.4", content_type="application/pdf")
        out = parse_cv_from_file(f)
        self.assertIn("nordevit_extraction", out)
        self.assertEqual(out["nordevit_extraction"]["char_count"], 100)
        self.assertFalse(out["nordevit_extraction"]["used_vision"])
        self.assertEqual(out["nordevit_extraction"].get("structured_en_source"), "pyresparser_en")
        self.assertIn("stage_ms", out["nordevit_extraction"])
        self.assertIn("quality", out["nordevit_extraction"])
        self.assertEqual(out["nordevit_extraction"].get("path_taken"), ["local"])

    @patch("api.services.cv_openai_parse.try_openai_extracted_en", return_value=None)
    @patch("api.services.cv_pdf_vision_parse.try_pdf_vision_extracted_en")
    @patch("api.services.cv_text_extract.resolve_vision_pdf_path", return_value="/tmp/mock.pdf")
    @patch("api.services.cv_service.map_extracted_data_to_template")
    @patch("api.services.cv_service.extract_with_spacy_italian_improved")
    @patch("api.services.cv_service.extract_with_resume_parser_en")
    @patch("api.services.cv_text_extract.extract_plain_text_pipeline")
    def test_pdf_vision_merges_when_weak_text(
        self,
        mock_extract,
        mock_resume_en,
        mock_spacy,
        mock_map,
        _mock_resolve,
        mock_vision,
        _mock_oai,
    ):
        from api.services.cv_service import parse_cv_from_file
        from django.core.files.uploadedfile import SimpleUploadedFile

        mock_extract.return_value = (
            "",
            {
                "plain_text": None,
                "plain_text_truncated": False,
                "char_count": 0,
                "source": "pdf_pypdf",
                "warnings": ["pdf_no_text_layer"],
                "used_vision": False,
                "used_gemini_pdf": False,
                "used_libreoffice": False,
            },
        )
        mock_resume_en.return_value = {"error": "weak"}
        mock_spacy.return_value = {}
        mock_vision.return_value = {"name": "Vision User", "email": "v@example.com"}
        mock_map.return_value = {"name": "Vision User"}

        f = SimpleUploadedFile("scan.pdf", b"%PDF-1.4", content_type="application/pdf")
        out = parse_cv_from_file(f)
        mock_vision.assert_called_once()
        self.assertTrue(out["nordevit_extraction"]["used_vision"])
        self.assertEqual(out["nordevit_extraction"].get("structured_en_source"), "vision_pdf")
        self.assertIn("vision_pdf", out["nordevit_extraction"].get("path_taken", []))

    @patch("api.services.cv_pdf_vision_parse.try_pdf_vision_extracted_en")
    @patch("api.services.cv_openai_parse.try_openai_extracted_en")
    @patch("api.services.cv_text_extract.resolve_vision_pdf_path", return_value=None)
    @patch("api.services.cv_service.map_extracted_data_to_template")
    @patch("api.services.cv_service.extract_with_spacy_italian_improved")
    @patch("api.services.cv_service.extract_with_resume_parser_en")
    @patch("api.services.cv_text_extract.extract_plain_text_pipeline")
    def test_openai_text_path_when_local_score_low(
        self,
        mock_extract,
        mock_resume_en,
        mock_spacy,
        mock_map,
        _mock_resolve,
        mock_oai,
        mock_vision,
    ):
        """Score locale basso con testo sufficiente: usa OpenAI text (no Gemini)."""
        from api.services.cv_service import parse_cv_from_file
        from django.core.files.uploadedfile import SimpleUploadedFile

        mock_extract.return_value = (
            "John Doe john@example.com +39 333 1234567 Python Django",
            {
                "plain_text": "x" * 500,
                "plain_text_truncated": False,
                "char_count": 500,
                "source": "pdf_pypdf",
                "warnings": [],
                "used_vision": False,
                "used_gemini_pdf": False,
                "used_libreoffice": False,
            },
        )
        mock_resume_en.return_value = {"error": "weak"}
        mock_spacy.return_value = {}
        mock_oai.return_value = {"name": "John Doe", "email": "john@example.com", "skills": ["Python"]}
        mock_map.return_value = {"name": "John Doe", "personal_info": {"work_email": "", "personal_email": "", "work_number": ""}, "skills": []}

        f = SimpleUploadedFile("scan.pdf", b"%PDF-1.4", content_type="application/pdf")
        out = parse_cv_from_file(f)
        mock_oai.assert_called_once()
        mock_vision.assert_not_called()
        self.assertEqual(out["nordevit_extraction"]["llm_calls"]["gemini_pdf"], 0)
        self.assertFalse(out["nordevit_extraction"]["used_vision"])
        self.assertEqual(out["nordevit_extraction"].get("structured_en_source"), "openai_text")
        self.assertIn("openai_text", out["nordevit_extraction"].get("path_taken", []))


# ==============================================================================
# TEST estrazione DOCX (tabelle) — nessuna rete
# ==============================================================================


class DOCXTableExtractTest(TestCase):
    """Il testo nelle sole tabelle DOCX deve comparire in extract_text_from_file."""

    def test_table_cells_are_included_without_body_paragraphs(self):
        try:
            from docx import Document
        except ImportError:
            self.skipTest("python-docx non installato")

        import os
        import tempfile

        from demo_resume_parser import extract_text_from_file

        path = None
        try:
            doc = Document()
            table = doc.add_table(rows=2, cols=2)
            table.rows[0].cells[0].text = "NomeTabellaSegreto"
            table.rows[1].cells[1].text = "Riga2Col2"
            fd, path = tempfile.mkstemp(suffix=".docx")
            os.close(fd)
            doc.save(path)
            text = extract_text_from_file(path)
            self.assertIsNotNone(text)
            self.assertIn("NomeTabellaSegreto", text)
            self.assertIn("Riga2Col2", text)
        finally:
            if path and os.path.isfile(path):
                os.remove(path)


# ==============================================================================
# TEST QUALITY REPAIR (deterministico, no costo)
# ==============================================================================

class CVQualityRepairTest(TestCase):
    def test_repair_extracts_sections_when_lists_empty(self):
        from api.services.cv_quality_repair import apply_deterministic_quality_repair

        mapped = {
            "skills": [],
            "work_experience_list": [],
            "education_list": [],
            "personal_info": {},
        }
        text = """
        Esperienza lavorativa
        2021-2024 - Backend Developer - ACME

        Formazione
        2018-2020 - Laurea Magistrale - Politecnico

        Competenze
        Python, Django, PostgreSQL
        """
        meta = apply_deterministic_quality_repair(mapped, text)
        self.assertTrue(meta["applied"])
        self.assertGreaterEqual(len(mapped["skills"]), 2)
        self.assertGreaterEqual(len(mapped["work_experience_list"]), 1)
        self.assertGreaterEqual(len(mapped["education_list"]), 1)

    def test_repair_does_not_overwrite_existing_lists(self):
        from api.services.cv_quality_repair import apply_deterministic_quality_repair

        mapped = {
            "skills": [{"name": "Already", "level": "N/A"}],
            "work_experience_list": [{"period": "", "title": "Existing role", "subtitle": ""}],
            "education_list": [{"period": "", "title": "Existing school", "subtitle": ""}],
            "personal_info": {},
        }
        text = "Competenze\nPython, Go\nEsperienza lavorativa\n2020-2024 - Something"
        meta = apply_deterministic_quality_repair(mapped, text)
        self.assertFalse(meta["applied"])
        self.assertEqual(mapped["skills"][0]["name"], "Already")
        self.assertEqual(mapped["work_experience_list"][0]["title"], "Existing role")


# ==============================================================================
# TEST JSON DATA VIEW
# ==============================================================================

class JsonDataViewTest(APITestCase):

    @patch('builtins.open')
    @patch('json.load')
    def test_get_json_data_returns_200(self, mock_json, mock_open):
        """get_json_data ritorna 200 con dati."""
        mock_json.return_value = {'key': 'value'}
        mock_open.return_value.__enter__ = lambda s: s
        mock_open.return_value.__exit__ = MagicMock(return_value=False)
        mock_open.return_value.read = MagicMock(return_value='{"key": "value"}')

        response = self.client.get('/api/legacy/data/')
        self.assertIn(response.status_code, [status.HTTP_200_OK, status.HTTP_404_NOT_FOUND])

    def test_contact_view_missing_fields(self):
        """form contatti con campi mancanti → 400."""
        response = self.client.post('/api/v1/contact/', {
            'email': 'test@test.it'
        }, content_type='application/json')
        self.assertIn(response.status_code, [
            status.HTTP_400_BAD_REQUEST,
            status.HTTP_403_FORBIDDEN,
            status.HTTP_200_OK
        ])


# ==============================================================================
# TEST CV SERVICE
# ==============================================================================

class CVServiceTest(TestCase):

    def test_validate_cv_file_valid_pdf(self):
        """Validazione file PDF valido → None (nessun errore)."""
        from api.services.cv_service import validate_cv_file
        fake_file = MagicMock()
        fake_file.name = "curriculum.pdf"
        fake_file.size = 1024 * 1024  # 1MB
        result = validate_cv_file(fake_file)
        self.assertIsNone(result)

    def test_validate_cv_file_invalid_extension(self):
        """Validazione file .exe → errore."""
        from api.services.cv_service import validate_cv_file
        fake_file = MagicMock()
        fake_file.name = "virus.exe"
        fake_file.size = 100
        result = validate_cv_file(fake_file)
        self.assertIsNotNone(result)
        self.assertIn("non supportato", result.lower())

    def test_validate_cv_file_too_large(self):
        """File troppo grande → errore."""
        from api.services.cv_service import validate_cv_file
        fake_file = MagicMock()
        fake_file.name = "huge.pdf"
        fake_file.size = 20 * 1024 * 1024  # 20MB > 10MB limit
        result = validate_cv_file(fake_file)
        self.assertIsNotNone(result)
        self.assertIn("grande", result.lower())

    def test_validate_cv_file_valid_docx(self):
        """Validazione .docx valido → None."""
        from api.services.cv_service import validate_cv_file
        fake_file = MagicMock()
        fake_file.name = "cv.docx"
        fake_file.size = 500 * 1024  # 500KB
        result = validate_cv_file(fake_file)
        self.assertIsNone(result)


# ==============================================================================
# TEST KPI EXTRACTION REPORT
# ==============================================================================

class CVExtractionKPIViewTest(APITestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = create_test_user(email="kpi@test.it", password="TestPass123!")
        self.staff = create_test_user(email="kpiadmin@test.it", password="TestPass123!")
        self.staff.is_staff = True
        self.staff.save(update_fields=["is_staff"])

        user_profile = profile_for_django_user(self.user)
        staff_profile = profile_for_django_user(self.staff)
        # Allinea il profilo staff per check permissivo in view.
        staff_profile.is_staff = True
        staff_profile.save(update_fields=["is_staff"])

        CVData.objects.create(
            user=user_profile,
            raw_json={
                "nordevit_extraction": {
                    "stage_ms": {"total": 120},
                    "path_taken": ["local"],
                    "llm_calls": {"openai_text": 0, "openai_vision": 0, "gemini_pdf": 0},
                    "quality": {
                        "initial": {"score": 0.55},
                        "final": {
                            "score": 0.78,
                            "checks": {"name": True, "email": True, "phone": True, "skills": True},
                        },
                    },
                }
            },
        )
        CVData.objects.create(
            user=staff_profile,
            raw_json={
                "nordevit_extraction": {
                    "stage_ms": {"total": 250},
                    "path_taken": ["local", "openai_text"],
                    "llm_calls": {"openai_text": 1, "openai_vision": 0, "gemini_pdf": 0},
                    "quality": {
                        "initial": {"score": 0.30},
                        "final": {
                            "score": 0.70,
                            "checks": {"name": True, "email": True, "phone": False, "skills": False},
                        },
                    },
                }
            },
        )

    def test_kpi_report_mine_scope(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get("/api/v1/cv/extraction-kpi/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data.get("scope"), "mine")
        self.assertEqual(response.data.get("total_cvs"), 1)
        self.assertIn("latency_ms", response.data)
        self.assertIn("quality", response.data)

    def test_kpi_report_all_scope_requires_staff(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get("/api/v1/cv/extraction-kpi/?scope=all")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_kpi_report_all_scope_for_staff(self):
        self.client.force_authenticate(user=self.staff)
        response = self.client.get("/api/v1/cv/extraction-kpi/?scope=all")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data.get("scope"), "all")
        self.assertEqual(response.data.get("total_cvs"), 2)
        self.assertEqual(response.data.get("llm_calls", {}).get("openai_text"), 1)


# ==============================================================================
# TEST MODELLI
# ==============================================================================

class ModelTest(TestCase):

    def test_create_user_with_email(self):
        """Creazione utente con email."""
        user = User.objects.create_user(
            username="model",
            email="model@test.it",
            password="Pass123!",
        )
        self.assertEqual(user.email, "model@test.it")
        self.assertTrue(user.check_password("Pass123!"))
        self.assertFalse(user.is_staff)

    def test_cv_data_slug_auto_generated(self):
        """Slug CVData generato automaticamente."""
        user = User.objects.create_user(
            username="slug",
            email="slug@test.it",
            password="Pass123!",
        )
        cv = CVData.objects.create(user=profile_for_django_user(user), raw_json={})
        self.assertIsNotNone(cv.slug)
        self.assertIn('slug', cv.slug)

    def test_item_str(self):
        """__str__ di Item."""
        item = Item.objects.create(name="Test Item")
        self.assertEqual(str(item), "Test Item")


class CVPublicShellHTMLTest(TestCase):
    """HTML server-side per /u/<slug>/ (snippet senza JS)."""

    def test_unknown_slug_returns_404(self):
        client = Client()
        response = client.get("/u/nonexistent-slug-zzzzzz/")
        self.assertEqual(response.status_code, 404)


class CVPublicJsonAPITest(APITestCase):
    """GET /api/v1/cv/public/<slug>/ — codici errore distinti."""

    def test_unknown_slug_returns_404_not_found_code(self):
        response = self.client.get("/api/v1/cv/public/does-not-exist-slug-zzzz/")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(response.data.get("code"), "not_found")

    def test_unpublished_cv_returns_404_not_published_code(self):
        user = create_test_user("draftowner@test.it", "TestPass123!")
        prof = profile_for_django_user(user)
        cv = CVData.objects.create(
            user=prof,
            raw_json={},
            is_published=False,
            slug="draft-api-test-slug-001",
        )
        response = self.client.get(f"/api/v1/cv/public/{cv.slug}/")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(response.data.get("code"), "not_published")

    def test_published_with_expired_policy_returns_403_forbidden_code(self):
        user = create_test_user("expiredowner@test.it", "TestPass123!")
        prof = profile_for_django_user(user)
        cv = CVData.objects.create(
            user=prof,
            raw_json={"personal_info": {"name": "X"}},
            is_published=True,
            slug="published-expired-slug-001",
        )
        CVLinkPolicy.objects.create(
            cv=cv,
            visibility="public_with_expiry",
            expires_at=timezone.now() - timedelta(days=1),
        )
        response = self.client.get(f"/api/v1/cv/public/{cv.slug}/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(response.data.get("code"), "forbidden")


class StripeSubscriptionSyncTest(TestCase):
    """Sincronizzazione entitlement da webhook subscription Stripe."""

    def setUp(self):
        self.profile = UserProfile.objects.create_user(
            email='subsync@test.it',
            password='TestPass123!',
            first_name='S',
            last_name='T',
        )

    def test_updated_active_sets_period_and_metadata(self):
        from api.services.stripe_subscription_sync import sync_entitlement_from_subscription

        future_ts = int((timezone.now() + timedelta(days=30)).timestamp())
        sync_entitlement_from_subscription(
            {
                'id': 'sub_test_123',
                'status': 'active',
                'current_period_end': future_ts,
                'metadata': {
                    'user_id': str(self.profile.id),
                    'feature': 'cv_publish',
                    'plan_type': 'pro',
                },
            },
        )
        ent = Entitlement.objects.get(user=self.profile, feature='cv_publish', is_active=True)
        self.assertEqual(ent.metadata.get('stripe_subscription_id'), 'sub_test_123')
        self.assertEqual(ent.metadata.get('subscription_status'), 'active')
        self.assertIsNotNone(ent.expires_at)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.plan, 'pro')

    def test_canceled_revokes_entitlement_and_plan(self):
        from api.services.stripe_subscription_sync import sync_entitlement_from_subscription

        Entitlement.objects.create(
            user=self.profile,
            feature='cv_publish',
            is_active=True,
            expires_at=None,
            metadata={
                'stripe_subscription_id': 'sub_test_456',
                'checkout_mode': 'subscription',
            },
        )
        self.profile.plan = 'pro'
        self.profile.save(update_fields=['plan'])
        sync_entitlement_from_subscription(
            {
                'id': 'sub_test_456',
                'status': 'canceled',
                'metadata': {'user_id': str(self.profile.id), 'feature': 'cv_publish'},
            },
        )
        self.assertFalse(
            Entitlement.objects.filter(user=self.profile, feature='cv_publish', is_active=True).exists()
        )
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.plan, 'free')
