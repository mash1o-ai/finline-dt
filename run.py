#!/usr/bin/env python3
"""Build and start the local FinLife PostgreSQL deployment."""
import argparse
import base64
from getpass import getpass
import os
from pathlib import Path
import secrets
import shlex
import ssl
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
ORIGIN = "https://localhost:8443"
CONTAINER_PYTHON = "/app/.venv/bin/python"
SECRET_FIELDS = ("POSTGRES_PASSWORD", "FINLIFE_PUBLIC_ORIGIN", "FINLIFE_AI_ENCRYPTION_KEY")

# Generate a localhost certificate inside the built backend image, using its
# existing cryptography library. This also works without OpenSSL on the host.
MAKE_TLS = """
from datetime import datetime, timedelta, timezone
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
import sys
key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
now = datetime.now(timezone.utc)
cert = (x509.CertificateBuilder().subject_name(subject).issuer_name(subject)
        .public_key(key.public_key()).serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5)).not_valid_after(now + timedelta(days=365))
        .add_extension(x509.SubjectAlternativeName([x509.DNSName("localhost")]), critical=False)
        .sign(key, hashes.SHA256()))
sys.stdout.buffer.write(cert.public_bytes(serialization.Encoding.PEM))
sys.stdout.buffer.write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                          serialization.NoEncryption()))
"""

CHECK_USER = """
from app.main import configured_path
from app.storage import engine_for
import sys
with engine_for(configured_path()).connect() as db:
    exists = db.exec_driver_sql("SELECT 1 FROM account WHERE username=?",
                                (sys.argv[1],)).scalar()
raise SystemExit(0 if exists else 3)
"""

CREATE_USER = """
from app.main import configured_path
from app.storage import provision
import sys
provision(configured_path(), sys.argv[1], sys.stdin.read())
"""


def prepare_environment(path):
    existing = path.read_text(encoding="utf-8") if path.exists() else ""
    settings = {}
    for line in existing.splitlines():
        name, separator, value = line.strip().removeprefix("export ").partition("=")
        if separator:
            settings[name.strip()] = value.strip().strip("'\"")
    if path.exists() and settings.get("POSTGRES_PASSWORD", "").upper() in {"", "REDACTED", "REDACTTED"}:
        raise ValueError(f"Set the existing PostgreSQL password in {path} before continuing.")
    if settings.get("FINLIFE_PUBLIC_ORIGIN", ORIGIN).split(" #", 1)[0] != ORIGIN:
        raise ValueError(f"Set FINLIFE_PUBLIC_ORIGIN={ORIGIN} in {path} for this localhost deployment.")
    additions = {
        "POSTGRES_PASSWORD": secrets.token_urlsafe(36),
        "FINLIFE_PUBLIC_ORIGIN": ORIGIN,
        "FINLIFE_AI_ENCRYPTION_KEY": base64.urlsafe_b64encode(secrets.token_bytes(32)).decode("ascii"),
    }
    additions = {key: value for key, value in additions.items() if key not in settings}
    if not additions:
        return
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    mode = "a" if path.exists() else "x"
    with open(path, mode, encoding="utf-8", opener=lambda name, flags: os.open(name, flags, 0o600)) as env_file:
        if existing and not existing.endswith("\n"):
            env_file.write("\n")
        for key, value in additions.items():
            env_file.write(f"{key}={value}\n")


def certificates(directory, compose):
    cert, key = directory / "localhost.pem", directory / "localhost-key.pem"
    if cert.exists() != key.exists():
        raise ValueError(f"Restore the missing TLS file in {directory} or move the remaining file aside.")
    generated = not cert.exists()
    if generated:
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        payload = compose("run", "--rm", "--no-deps", "-T", "backend",
                          CONTAINER_PYTHON, "-c", MAKE_TLS, capture_output=True).stdout
        certificate, marker, private = payload.partition("-----BEGIN PRIVATE KEY-----")
        if not marker or not certificate.startswith("-----BEGIN CERTIFICATE-----"):
            raise ValueError("The backend did not generate a valid PEM pair.")
        with cert.open("x", encoding="ascii") as file:
            file.write(certificate)
        with key.open("x", encoding="ascii") as file:
            file.write(marker + private)
    ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER).load_cert_chain(cert, key)
    if generated:
        # The container's unprivileged Nginx reads these bind mounts.
        # The Linux parent directory remains private.
        cert.chmod(0o644)
        key.chmod(0o644)
    return generated


def ensure_user(compose, username):
    args = ("exec", "-T", "backend", CONTAINER_PYTHON, "-c")
    result = compose(*args, CHECK_USER, username, check=False)
    if result.returncode == 0:
        return
    if result.returncode != 3:
        raise RuntimeError("Could not check the account in PostgreSQL.")
    if not sys.stdin.isatty():
        raise ValueError("Open an interactive terminal to set the new account passphrase.")
    password = getpass(f"Choose a passphrase for {username} (12–256 characters): ")
    if not 12 <= len(password) <= 256:
        raise ValueError("Choose a passphrase between 12 and 256 characters, then run again.")
    if getpass("Confirm passphrase: ") != password:
        raise ValueError("The passphrases did not match. Run again to create the account.")
    compose(*args, CREATE_USER, username, input=password)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--username", default="finlife", help="Account to provision if absent (default: finlife)")
    args = parser.parse_args()
    username = args.username.strip().casefold()
    if not username.isprintable() or len(username) > 80:
        parser.error("Enter a username between 1 and 80 printable characters.")
    env_file = ROOT / "local" / "finlife-postgres.env"
    compose_args = ["docker", "compose", "--env-file", str(env_file), "-f", "compose.postgres.yaml"]
    environment = {key: value for key, value in os.environ.items() if key not in SECRET_FIELDS}

    def compose(*args, check=True, **kwargs):
        return subprocess.run([*compose_args, *args], cwd=ROOT, env=environment,
                              check=check, text=True, encoding="utf-8", **kwargs)

    try:
        subprocess.run(["docker", "compose", "version"], cwd=ROOT, check=True)
        subprocess.run(["docker", "info", "--format", "{{.ServerVersion}}"], cwd=ROOT, check=True)
        prepare_environment(env_file)
        compose("build", "backend", "frontend")
        generated = certificates(ROOT / "local" / "tls", compose)
        compose("up", "--wait", "--wait-timeout", "180")
        ensure_user(compose, username)
    except FileNotFoundError as error:
        print(f"Setup could not find a required file or command: {error.filename}", file=sys.stderr)
        return 1
    except subprocess.CalledProcessError:
        print("Docker setup failed. Check the output above and inspect the service logs with "
              f"{shlex.join([*compose_args, 'logs', 'db', 'migrate', 'backend', 'frontend'])}.", file=sys.stderr)
        return 1
    except (OSError, ValueError, RuntimeError) as error:
        print(f"Setup stopped. {error}", file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        print("Setup cancelled. Run again to continue.", file=sys.stderr)
        return 1
    print(f"FinLife is ready at {ORIGIN}. Sign in as {username}.")
    if generated:
        print("This run created a self-signed localhost certificate. Trust it locally or use your existing mkcert pair.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
