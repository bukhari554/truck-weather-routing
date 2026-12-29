"""WSGI entry point. Also used by hosts that import this file directly (e.g. Vercel)."""

import os
import sys
from pathlib import Path

# Make `config` and `routing` importable no matter which directory the host starts in.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

from django.core.wsgi import get_wsgi_application  # noqa: E402

application = get_wsgi_application()
app = application
