# AI assistance: ChatGPT helped scaffold these automated integration tests.
# Run with: python -m unittest -v test_app
import os
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

os.environ.setdefault("SECRET_KEY", "test-only-secret-key-not-for-deployment")
from app import app, get_db, init_db, local_now


class CareerPilotTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.original_database = app.config["DATABASE"]
        self.original_testing = app.config["TESTING"]
        app.config.update(TESTING=True, DATABASE=str(Path(self.temp.name) / "test.db"))
        with app.app_context():
            init_db()
        self.client = app.test_client()
        self.addCleanup(self.cleanup_db)

    def cleanup_db(self):
        app.config.update(DATABASE=self.original_database, TESTING=self.original_testing)
        self.temp.cleanup()

    def post(self, path, values=None, client=None, follow=True):
        client = client or self.client
        with client.session_transaction() as session:
            token = session["csrf_token"]
        return client.post(path, data={"csrf_token": token, **(values or {})}, follow_redirects=follow)

    def register_login(self, email="student@example.com", client=None):
        client = client or self.client
        self.assertEqual(client.get("/register").status_code, 200)
        result = self.post("/register", {"name": "Test Student", "email": email,
                           "password": "CareerTest123", "confirmation": "CareerTest123"}, client)
        self.assertIn(b"Account created", result.data)
        result = self.post("/login", {"email": email, "password": "CareerTest123"}, client)
        self.assertIn(b"Welcome, Test Student", result.data)

    def add_record(self, company="Example Tech", status="Applied"):
        result = self.post("/applications/add", {"company": company, "position": "SE Intern", "status": status})
        self.assertIn(b"Application added", result.data)
        with app.app_context():
            return get_db().execute("SELECT MAX(id) FROM applications").fetchone()[0]

    def test_authentication_and_csrf(self):
        self.assertEqual(self.client.get("/").status_code, 302)
        self.assertEqual(self.client.post("/register", data={}).status_code, 400)
        self.client.get("/register")
        result = self.post("/register", {"name": "Test", "email": "test@example.com",
                           "password": "password123", "confirmation": "different"})
        self.assertIn(b"Passwords do not match", result.data)
        self.register_login()
        with app.app_context():
            row = get_db().execute("SELECT password_hash FROM users").fetchone()
            self.assertNotEqual(row[0], "CareerTest123")
        self.post("/logout")
        self.assertEqual(self.client.get("/applications").status_code, 302)
        result = self.post("/login", {"email": "student@example.com", "password": "wrong"})
        self.assertIn(b"Invalid email or password", result.data)
        self.client.get("/register")
        result = self.post("/register", {"name": "Duplicate", "email": "student@example.com",
                           "password": "CareerTest123", "confirmation": "CareerTest123"})
        self.assertIn(b"already registered", result.data)

    def test_application_crud_search_filter_and_validation(self):
        self.register_login()
        record_id = self.add_record()
        other_id = self.add_record("Other Company", "Saved")
        self.assertNotEqual(record_id, other_id)
        self.assertIn(b"Example Tech", self.client.get("/applications?search=Example").data)
        self.assertNotIn(b"Other Company", self.client.get("/applications?search=Example").data)
        self.assertIn(b"Other Company", self.client.get("/applications?status=Saved").data)
        self.assertEqual(self.client.get(f"/applications/{record_id}/edit").status_code, 200)
        result = self.post(f"/applications/{record_id}/edit", {"company": "Example Tech", "position": "SE Intern", "status": "Offer"})
        self.assertIn(b"Application updated", result.data)
        result = self.post("/applications/add", {"company": "Unsafe", "position": "Intern", "status": "Applied", "job_url": "javascript:alert(1)"})
        self.assertIn(b"valid HTTP or HTTPS", result.data)
        result = self.client.get("/")
        self.assertIn(b"100% of submitted applications", result.data)
        self.post(f"/applications/{record_id}/delete")
        self.assertNotIn(b"Example Tech", self.client.get("/applications").data)

    def test_interviews_preparation_and_cascade(self):
        self.register_login()
        record_id = self.add_record(status="Interview")
        upcoming = (local_now() + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M")
        self.assertEqual(self.client.get("/interviews").status_code, 200)
        result = self.post("/interviews", {"application_id": record_id, "interview_date": upcoming, "interview_type": "Technical"})
        self.assertIn(b"Interview scheduled", result.data)
        with app.app_context():
            interview_id = get_db().execute("SELECT id FROM interviews").fetchone()[0]
        self.assertEqual(self.client.get(f"/interviews/{interview_id}/edit").status_code, 200)
        self.post(f"/interviews/{interview_id}/edit", {"application_id": record_id, "interview_date": upcoming, "interview_type": "HR"})
        self.assertIn(b"HR", self.client.get("/interviews").data)
        self.assertEqual(self.client.get("/preparation").status_code, 200)
        self.post("/preparation", {"title": "Practice SQL", "category": "Technical"})
        with app.app_context():
            task_id = get_db().execute("SELECT id FROM preparation_tasks").fetchone()[0]
        self.post(f"/preparation/{task_id}/toggle")
        self.assertIn(b"1 of 1 complete", self.client.get("/preparation").data)
        self.assertEqual(self.client.get("/").status_code, 200)
        self.post(f"/preparation/{task_id}/delete")
        self.post(f"/applications/{record_id}/delete")
        with app.app_context():
            self.assertEqual(get_db().execute("SELECT COUNT(*) FROM interviews").fetchone()[0], 0)

    def test_account_isolation(self):
        self.register_login()
        record_id = self.add_record("Private Company")
        upcoming = (local_now() + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M")
        self.post("/interviews", {"application_id": record_id, "interview_date": upcoming, "interview_type": "HR"})
        self.post("/preparation", {"title": "Private task", "category": "General"})
        with app.app_context():
            interview_id = get_db().execute("SELECT id FROM interviews").fetchone()[0]
            task_id = get_db().execute("SELECT id FROM preparation_tasks").fetchone()[0]
        second = app.test_client()
        self.register_login("second@example.com", second)
        self.assertNotIn(b"Private Company", second.get("/applications").data)
        self.assertEqual(second.get(f"/applications/{record_id}/edit").status_code, 404)
        self.assertEqual(self.post(f"/applications/{record_id}/delete", client=second).status_code, 404)
        self.assertEqual(second.get(f"/interviews/{interview_id}/edit").status_code, 404)
        self.assertEqual(self.post(f"/interviews/{interview_id}/delete", client=second).status_code, 404)
        self.assertEqual(self.post(f"/preparation/{task_id}/toggle", client=second).status_code, 404)
        self.assertEqual(self.post(f"/preparation/{task_id}/delete", client=second).status_code, 404)
        self.assertIn(b"Private Company", self.client.get("/applications").data)


if __name__ == "__main__":
    unittest.main()
