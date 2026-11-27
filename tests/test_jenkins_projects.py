import importlib.util
import os
import tempfile
import unittest
from unittest.mock import MagicMock

from botocore.exceptions import ClientError


REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def load_module(module_name: str, rel_path: str):
    full_path = os.path.join(REPO_ROOT, rel_path)
    spec = importlib.util.spec_from_file_location(module_name, full_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestProject1TodoApp(unittest.TestCase):
    def setUp(self):
        self.p1 = load_module("project1_app", os.path.join("Project-1", "app.py"))
        self.p1.tasks.clear()
        self.client = self.p1.app.test_client()

    def test_health_endpoint(self):
        resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["status"], "healthy")

    def test_add_and_delete_task(self):
        resp = self.client.post("/add", data={"content": "Fix Jenkins pipeline"}, follow_redirects=True)
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Fix Jenkins pipeline", resp.data)

        resp_del = self.client.get("/delete/0", follow_redirects=True)
        self.assertEqual(resp_del.status_code, 200)
        self.assertNotIn(b"Fix Jenkins pipeline", resp_del.data)


class TestProject2AuthApp(unittest.TestCase):
    def setUp(self):
        self.fd, self.db_path = tempfile.mkstemp(suffix=".db")
        os.environ["DB_PATH"] = self.db_path
        self.p2 = load_module("project2_app", os.path.join("Project-2", "app.py"))
        self.p2.create_table()
        self.client = self.p2.app.test_client()

    def tearDown(self):
        os.environ.pop("DB_PATH", None)
        os.close(self.fd)
        if os.path.exists(self.db_path):
            os.unlink(self.db_path)

    def test_health_endpoint(self):
        resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["status"], "healthy")

    def test_register_hashes_password_and_allows_login(self):
        reg = self.client.post(
            "/register",
            data={"username": "sre_user", "password": "StrongPassword123", "email": "sre@example.com"},
        )
        self.assertEqual(reg.status_code, 200)
        self.assertIn(b"You have successfully registered!", reg.data)

        with self.p2.get_connection() as conn:
            stored_pw = conn.execute("SELECT password FROM accounts WHERE username = ?", ("sre_user",)).fetchone()[0]
        self.assertNotEqual(stored_pw, "StrongPassword123")

        bad_login = self.client.post("/login", data={"username": "sre_user", "password": "WrongPassword"})
        self.assertIn(b"Incorrect username / password!", bad_login.data)

        good_login = self.client.post("/login", data={"username": "sre_user", "password": "StrongPassword123"})
        self.assertEqual(good_login.status_code, 200)
        self.assertIn(b"Hi sre_user!!", good_login.data)

    def test_duplicate_username_rejected(self):
        payload = {"username": "dupuser", "password": "Password1", "email": "dup@example.com"}
        self.client.post("/register", data=payload)
        second = self.client.post("/register", data=payload)
        self.assertIn(b"Account already exists!", second.data)


class TestBoto3AwsScripts(unittest.TestCase):
    def setUp(self):
        self.create_ecr = load_module("create_ecr", os.path.join("Project-2", "create_ecr.py"))
        self.delete_ecr = load_module("fetch_and_delete_ecr", os.path.join("Project-2", "fetch_and_delete_ecr.py"))
        self.ecs = load_module("create_ecs_cluster", os.path.join("Project-2", "create_ecs_cluster.py"))

    def test_ensure_ecr_repository_creates_when_missing(self):
        client = MagicMock()
        client.describe_repositories.side_effect = ClientError(
            {"Error": {"Code": "RepositoryNotFoundException", "Message": "Not found"}},
            "DescribeRepositories",
        )
        client.create_repository.return_value = {
            "repository": {"repositoryArn": "arn:aws:ecr:ap-south-1:111122223333:repository/flask-login-app"}
        }
        arn = self.create_ecr.ensure_ecr_repository("flask-login-app", "ap-south-1", ecr_client=client)
        self.assertIn("flask-login-app", arn)
        client.create_repository.assert_called_once()

    def test_fetch_and_delete_ecr_skips_when_missing(self):
        client = MagicMock()
        client.describe_repositories.side_effect = ClientError(
            {"Error": {"Code": "RepositoryNotFoundException", "Message": "Not found"}},
            "DescribeRepositories",
        )
        self.assertFalse(self.delete_ecr.fetch_and_delete_ecr("missing-repo", "ap-south-1", ecr_client=client))

    def test_ecs_role_arn_and_service_update(self):
        os.environ["AWS_ACCOUNT_ID"] = "111122223333"
        os.environ["ECS_SUBNETS"] = "subnet-111,subnet-222"
        os.environ["ECS_SECURITY_GROUPS"] = "sg-111"
        try:
            self.assertEqual(self.ecs.resolve_aws_account_id(), "111122223333")
            self.assertEqual(self.ecs.parse_csv_env("ECS_SUBNETS"), ["subnet-111", "subnet-222"])

            ecs_client = MagicMock()
            ecs_client.describe_services.return_value = {"services": [{"status": "ACTIVE"}]}
            ecs_client.update_service.return_value = {"service": {"serviceName": "svc-1"}}

            svc = self.ecs.create_or_update_ecs_service(
                ecs_client, "my-cluster", "svc-1", "arn:td", 1, ["subnet-111"], ["sg-111"]
            )
            self.assertEqual(svc, "svc-1")
            ecs_client.update_service.assert_called_once()
        finally:
            os.environ.pop("AWS_ACCOUNT_ID", None)
            os.environ.pop("ECS_SUBNETS", None)
            os.environ.pop("ECS_SECURITY_GROUPS", None)


if __name__ == "__main__":
    unittest.main()
