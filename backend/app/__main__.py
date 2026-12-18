import argparse
import os
import time
from getpass import getpass

import uvicorn

from .local_retention import database_lock, maintain, managed_backup, managed_restore
from .main import configured_path, local_app
from .storage import migrate, postgres_url, provision

parser = argparse.ArgumentParser(description="FinLife local foundation")
parser.add_argument("action", choices=("migrate", "provision", "serve", "backup", "restore", "prune", "migrate-hosted", "provision-hosted"))
parser.add_argument("value", nargs="?", help="Username for provision or managed backup path for restore")
parser.add_argument("--port", default=8765, type=int)
args = parser.parse_args()
path = configured_path()
if args.action in {"migrate-hosted", "provision-hosted"}:
    path = os.environ.get("DATABASE_URL")
    if postgres_url(path) is None:
        parser.error("Set DATABASE_URL to the dedicated hosted PostgreSQL database")
if args.action in {"migrate", "migrate-hosted"}:
    migrate(path)
elif args.action in {"provision", "provision-hosted"}:
    if not args.value or not 1 <= len(args.value.strip()) <= 80:
        parser.error("Provide a username between 1 and 80 characters")
    password = getpass("Account passphrase: ")
    if not 12 <= len(password) <= 256:
        parser.error("Enter a passphrase between 12 and 256 characters")
    provision(path, args.value, password)
elif args.action in {"backup", "restore", "prune"}:
    now = int(time.time())
    try:
        if args.action == "backup":
            print(managed_backup(path, now))
        elif args.action == "restore":
            if not args.value:
                parser.error("Provide a managed backup path")
            managed_restore(path, args.value, now)
        else:
            with database_lock(path):
                maintain(path, now)
    except (ValueError, OSError) as error:
        parser.exit(1, str(error) + "\n")
else:
    migrate(path)
    uvicorn.run(local_app(), host="127.0.0.1", port=args.port, access_log=False)
