"""The real app: uvicorn app.server:app"""
import logging

from app.config import load_settings
from app.main import create_app
from app.sarvam import connect
from app.store import Store

# uvicorn's access log would print visitors' network addresses.
logging.getLogger("uvicorn.access").disabled = True

settings = load_settings()
app = create_app(settings, Store(settings.db_path, settings.database_url), connect())
