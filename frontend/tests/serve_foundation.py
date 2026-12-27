"""Start the built application against an isolated synthetic database."""
import os, sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn
from cryptography.fernet import Fernet

from app.main import create_app
from app.storage import migrate, provision

with TemporaryDirectory() as directory:
    database = Path(directory) / "smoke.sqlite"
    migrate(database)
    provision(database, "insurance-demo", "synthetic browser passphrase")
    provision(database, "demo", "synthetic browser passphrase")
    provision(database, "forecast-demo", "synthetic browser passphrase")
    provision(database, "scenario-demo", "synthetic browser passphrase")
    provision(database, "model-demo", "synthetic browser passphrase")
    provision(database, "entry-demo", "synthetic browser passphrase")
    provision(database, "loan-demo", "synthetic browser passphrase")
    provision(database, "access-demo", "synthetic browser passphrase")
    provision(database, "screen-demo", "synthetic browser passphrase")
    provision(database, "canvas-demo", "synthetic browser passphrase")
    provision(database, "portfolio-demo", "synthetic browser passphrase")
    provision(database, "document-demo", "synthetic browser passphrase")
    provision(database, "salary-demo", "synthetic browser passphrase")
    provision(database, "question-demo", "synthetic browser passphrase")
    provision(database, "cas-demo", "synthetic browser passphrase")
    provision(database, "price-demo", "synthetic browser passphrase")
    provision(database, "asset-demo", "synthetic browser passphrase")
    provision(database, "impact-demo", "synthetic browser passphrase")
    provision(database, "chat-demo", "synthetic browser passphrase")
    provision(database, "provider-demo", "synthetic browser passphrase")
    provision(database, "receipt-demo", "synthetic browser passphrase")
    provision(database, "planning-demo", "synthetic browser passphrase")
    provision(database, "guidance-demo", "synthetic browser passphrase")
    provision(database, "p2-demo", "synthetic browser passphrase")
    provision(database, "p3-demo", "synthetic browser passphrase")
    provision(database, "review-demo", "synthetic browser passphrase")
    provision(database, "scope-demo", "synthetic browser passphrase")
    provision(database, "cashflow-demo", "synthetic browser passphrase")
    provision(database, "retention-demo", "synthetic browser passphrase")
    provision(database, "sample-demo", "synthetic browser passphrase")
    provision(database, "family-member", "synthetic browser passphrase")
    provision(database, "requester-demo", "synthetic browser passphrase")
    provision(database, "operator-demo", "synthetic browser passphrase")
    with sqlite3.connect(database) as db:
        os.environ["FINLIFE_SUPPORT_IDS"] = db.execute("SELECT id FROM account WHERE username=?", ("operator-demo",)).fetchone()[0]
    os.environ["FINLIFE_AI_ENCRYPTION_KEY"] = Fernet.generate_key().decode()
    assets = Path(__file__).resolve().parents[1] / "dist"
    uvicorn.run(create_app(database, static_dir=assets, local_retention=True), host="127.0.0.1", port=8765, access_log=False)
