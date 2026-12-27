"""The real app: uvicorn app.server:app"""
import logging
import os

from app.config import load_settings
from app.main import create_app
from app.performer import connect as connect_performer
from app.sarvam import connect
from app.startup import check_environment
from app.store import Store

# uvicorn's access log would print visitors' network addresses.
logging.getLogger("uvicorn.access").disabled = True

check_environment(os.environ)
settings = load_settings()
store, sarvam = Store(settings.db_path, settings.database_url, many_copies=settings.many_copies), connect()
app = create_app(settings, store, sarvam, connect_performer(settings, store, sarvam.client))
