"""Where Vercel finds the app. Everywhere else it is started as app.server:app."""
from app import server

app = server.app
