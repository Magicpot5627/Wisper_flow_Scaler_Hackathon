"""Entry point for cPanel's "Setup Python App" (Passenger).

Passenger speaks WSGI and FastAPI speaks ASGI, so a2wsgi sits in between.
Settings (database, API keys) come from the environment variables set in cPanel,
or from project_build/.env if that file exists.

Works whether this file sits in backend/ or in the folder above it (the one holding
backend/ and frontend/), so it doesn't matter which of the two is the Application root.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = HERE if os.path.isfile(os.path.join(HERE, "main.py")) else os.path.join(HERE, "backend")
sys.path.insert(0, BACKEND)

from a2wsgi import ASGIMiddleware  # noqa: E402

from main import app  # noqa: E402

application = ASGIMiddleware(app)
