import io
import shutil
import zipfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings

from apps.accounts.models import Role
from apps.common.models import AuditLog
from apps.common.testing import BaseAPITestCase, client_for, make_user
from apps.jobs.tests import recruiter_with_company

from .models import Resume
from .services import extract_text

RESUME_TEXT = ("Asha Rao. Python and Django developer. Built a hotel booking API with PostgreSQL and Redis caching. "
               "B.Tech in Computer Science from TKR Engineering College.")


def make_pdf(text=RESUME_TEXT):
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(72, 720, text)
    c.save()
    return buf.getvalue()


def make_docx(text=RESUME_TEXT):
    from docx import Document
    doc = Document()
    doc.add_paragraph(text)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def upload(client, name, data, url="/api/v1/candidates/resumes/"):
    return client.post(url, {"file": SimpleUploadedFile(name, data)}, format="multipart")


class ResumeTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.user = make_user("c@example.com")
        self.client_ = client_for(self.user)

    def tearDown(self):
        shutil.rmtree("/tmp/interviewpro-test-private", ignore_errors=True)

    def test_pdf_upload_extracts_text_and_becomes_primary(self):
        r = upload(self.client_, "My Resume.pdf", make_pdf())
        self.assertEqual(r.status_code, 201, r.content)
        body = r.json()
        self.assertEqual(body["status"], "PROCESSED")
        self.assertTrue(body["is_primary"])
        resume = Resume.objects.get()
        self.assertIn("Django", resume.extracted_text)
        self.assertNotIn("file", body)  # storage path never exposed

    def test_docx_upload(self):
        r = upload(self.client_, "cv.docx", make_docx())
        self.assertEqual(r.status_code, 201, r.content)
        self.assertIn("PostgreSQL", Resume.objects.get().extracted_text)

    def test_rejects_wrong_extension_and_fake_files(self):
        self.assertEqual(upload(self.client_, "cv.txt", b"hello").status_code, 400)
        self.assertEqual(upload(self.client_, "virus.pdf", b"MZ\x90\x00 not a pdf").status_code, 400)
        self.assertEqual(upload(self.client_, "fake.docx", b"plain text").status_code, 400)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("hello.txt", "x")
        self.assertEqual(upload(self.client_, "zip.docx", buf.getvalue()).status_code, 400)
        self.assertEqual(Resume.objects.count(), 0)

    @override_settings(RESUME_MAX_BYTES=1024)
    def test_rejects_oversized_file(self):
        r = upload(self.client_, "big.pdf", b"%PDF-" + b"0" * 5000)
        self.assertEqual(r.status_code, 413)

    def test_rejects_empty_file(self):
        self.assertEqual(upload(self.client_, "empty.pdf", b"").status_code, 400)

    def test_duplicate_and_limit(self):
        data = make_pdf()
        self.assertEqual(upload(self.client_, "a.pdf", data).status_code, 201)
        self.assertEqual(upload(self.client_, "b.pdf", data).status_code, 409)
        for i in range(4):
            self.assertEqual(upload(self.client_, f"r{i}.pdf", make_pdf(RESUME_TEXT + f" extra {i}")).status_code, 201)
        self.assertEqual(upload(self.client_, "sixth.pdf", make_pdf(RESUME_TEXT + " sixth")).status_code, 409)

    def test_pdf_without_text_is_marked_failed(self):
        r = upload(self.client_, "blank.pdf", make_pdf(" "))
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["status"], "FAILED")

    def test_garbage_pdf_never_crashes_extraction(self):
        r = upload(self.client_, "broken.pdf", b"%PDF-1.4 garbage garbage")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["status"], "FAILED")

    def test_extract_text_caps_length(self):
        with override_settings(RESUME_TEXT_MAX_CHARS=80):
            text, _ = extract_text(".docx", make_docx("word " * 200))
        self.assertLessEqual(len(text), 80)

    def test_primary_switch_and_delete_promotes_next(self):
        a = upload(self.client_, "a.pdf", make_pdf("A " * 40)).json()["id"]
        b = upload(self.client_, "b.pdf", make_pdf("B " * 40)).json()["id"]
        self.assertFalse(Resume.objects.get(public_id=b).is_primary)
        self.client_.post(f"/api/v1/candidates/resumes/{b}/set-primary/")
        self.assertTrue(Resume.objects.get(public_id=b).is_primary)
        self.assertFalse(Resume.objects.get(public_id=a).is_primary)
        self.assertEqual(self.client_.delete(f"/api/v1/candidates/resumes/{b}/").status_code, 204)
        self.assertTrue(Resume.objects.get(public_id=a).is_primary)

    def test_delete_removes_stored_file(self):
        rid = upload(self.client_, "a.pdf", make_pdf()).json()["id"]
        path = Resume.objects.get(public_id=rid).file.path
        import os
        self.assertTrue(os.path.exists(path))
        self.client_.delete(f"/api/v1/candidates/resumes/{rid}/")
        self.assertFalse(os.path.exists(path))

    def test_owner_can_download_and_preview(self):
        rid = upload(self.client_, "a.pdf", make_pdf()).json()["id"]
        r = self.client_.get(f"/api/v1/candidates/resumes/{rid}/download/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "application/pdf")
        self.assertIn("attachment", r["Content-Disposition"])
        self.assertEqual(r["X-Content-Type-Options"], "nosniff")
        self.assertIn("Django", self.client_.get(f"/api/v1/candidates/resumes/{rid}/preview/").json()["text"])

    def test_other_candidate_cannot_access(self):
        rid = upload(self.client_, "a.pdf", make_pdf()).json()["id"]
        other = client_for(make_user("o@example.com"))
        base = f"/api/v1/candidates/resumes/{rid}/"
        self.assertEqual(other.get(base + "download/").status_code, 404)
        self.assertEqual(other.get(base + "preview/").status_code, 404)
        self.assertEqual(other.delete(base).status_code, 404)
        self.assertEqual(other.get("/api/v1/candidates/resumes/").json(), [])

    def test_recruiter_access_requires_relationship_and_is_audited(self):
        rid = upload(self.client_, "a.pdf", make_pdf()).json()["id"]
        recruiter = recruiter_with_company("r@example.com", "Acme")
        rc = client_for(recruiter)
        base = f"/api/v1/candidates/resumes/{rid}/"
        self.assertEqual(rc.get(base + "download/").status_code, 404)  # no relationship yet
        job = rc.post("/api/v1/jobs/", {"title": "Dev", "description": "A real job description here.", "status": "OPEN"},
                      format="json").json()["id"]
        self.client_.post("/api/v1/applications/", {"job": job}, format="json")
        self.assertEqual(rc.get(base + "download/").status_code, 200)
        self.assertTrue(AuditLog.objects.filter(action="resume.download", actor=recruiter).exists())
        self.assertEqual(rc.get("/api/v1/candidates/resumes/").status_code, 403)  # recruiters cannot list/upload
        self.assertEqual(rc.delete(base).status_code, 403)
        # a recruiter at another company still has no access
        other = client_for(recruiter_with_company("o2@example.com", "Other"))
        self.assertEqual(other.get(base + "download/").status_code, 404)

    def test_application_attaches_primary_resume(self):
        upload(self.client_, "a.pdf", make_pdf())
        recruiter = recruiter_with_company("r@example.com", "Acme")
        job = client_for(recruiter).post("/api/v1/jobs/", {"title": "Dev", "description": "A real job description here.",
                                                            "status": "OPEN"}, format="json").json()["id"]
        r = self.client_.post("/api/v1/applications/", {"job": job}, format="json")
        self.assertEqual(r.json()["resume_name"], "a.pdf")

    def test_anonymous_and_recruiter_cannot_upload(self):
        from rest_framework.test import APIClient
        self.assertEqual(upload(APIClient(), "a.pdf", make_pdf()).status_code, 401)
        rc = client_for(make_user("r@example.com", role=Role.RECRUITER))
        self.assertEqual(upload(rc, "a.pdf", make_pdf()).status_code, 403)
