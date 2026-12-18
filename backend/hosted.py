"""FastAPI service behind the same Vercel origin as the frontend."""

import os

from app.main import create_app

app = create_app(os.environ["DATABASE_URL"], hosted=True)
