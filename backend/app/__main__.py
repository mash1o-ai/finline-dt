import argparse
from getpass import getpass

import uvicorn

from .main import configured_path, local_app
from .storage import migrate, provision

parser = argparse.ArgumentParser(description="FinLife local foundation")
parser.add_argument("action", choices=("migrate", "provision", "serve"))
parser.add_argument("username", nargs="?")
parser.add_argument("--port", default=8765, type=int)
args = parser.parse_args()
path = configured_path()
if args.action == "migrate":
    migrate(path)
elif args.action == "provision":
    if not args.username or not 1 <= len(args.username.strip()) <= 80:
        parser.error("Provide a username between 1 and 80 characters")
    password = getpass("Local account passphrase: ")
    if not 12 <= len(password) <= 256:
        parser.error("Enter a passphrase between 12 and 256 characters")
    provision(path, args.username, password)
else:
    migrate(path)
    uvicorn.run(local_app(), host="127.0.0.1", port=args.port, access_log=False)
