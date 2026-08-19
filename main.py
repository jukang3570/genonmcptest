"""GenOS code-serving application entrypoint."""

from service import service


# Common ASGI/Gunicorn entrypoint names.
app = service
application = service
