"""Host-side Docker launcher checks without changing a running stack."""
import base64
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import run


class DockerLauncherTest(unittest.TestCase):
    def test_new_environment_is_stable(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "local" / "finlife-postgres.env"
            run.prepare_environment(path)
            original = path.read_text()
            settings = dict(line.split("=", 1) for line in original.splitlines())
            self.assertEqual(settings["FINLIFE_PUBLIC_ORIGIN"], run.ORIGIN)
            self.assertGreaterEqual(len(settings["POSTGRES_PASSWORD"]), 40)
            self.assertEqual(len(base64.urlsafe_b64decode(settings["FINLIFE_AI_ENCRYPTION_KEY"])), 32)
            run.prepare_environment(path)
            self.assertEqual(path.read_text(), original)

    def test_existing_database_credentials_are_preserved(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "finlife-postgres.env"
            original = "POSTGRES_PASSWORD='existing-fixture'\n"
            path.write_text(original)
            run.prepare_environment(path)
            self.assertTrue(path.read_text().startswith(original))
            self.assertEqual(path.read_text().count("POSTGRES_PASSWORD="), 1)
            path.write_text("POSTGRES_PASSWORD=REDACTED\n")
            with self.assertRaisesRegex(ValueError, "existing PostgreSQL password"):
                run.prepare_environment(path)
            self.assertEqual(path.read_text(), "POSTGRES_PASSWORD=REDACTED\n")

    def test_generated_certificate_pair_is_valid_and_reused(self):
        with TemporaryDirectory() as directory:
            compose = Mock(side_effect=lambda *args, **kwargs: subprocess.run(
                [sys.executable, "-c", args[-1]], capture_output=True, text=True, check=True))
            path = Path(directory) / "tls"
            self.assertTrue(run.certificates(path, compose))
            self.assertFalse(run.certificates(path, compose))
            compose.assert_called_once()

    def test_account_creation_uses_stdin_and_existing_account_is_untouched(self):
        compose = Mock(side_effect=[Mock(returncode=3), Mock(returncode=0), Mock(returncode=0)])
        password = "synthetic launch passphrase"
        with patch.object(run.sys.stdin, "isatty", return_value=True), patch.object(
            run, "getpass", side_effect=[password, password]
        ) as prompt:
            run.ensure_user(compose, "owner")
            run.ensure_user(compose, "owner")
        self.assertEqual(prompt.call_count, 2)
        self.assertNotIn(password, compose.call_args_list[1].args)
        self.assertEqual(compose.call_args_list[1].kwargs["input"], password)
        self.assertEqual(compose.call_count, 3)
