"""Serve the built React SPA from Django for centralized single-origin deployment."""
import mimetypes
from pathlib import Path

from django.conf import settings
from django.http import FileResponse, HttpResponse


def frontend(request, path=''):
    dist = (Path(settings.BASE_DIR).parent / 'frontend' / 'dist').resolve()
    if not dist.exists():
        return HttpResponse(
            'Frontend build not found. Run "npm install && npm run build" inside frontend/, '
            'or start the Vite dev server on port 5173.',
            content_type='text/plain', status=404
        )
    if path:
        candidate = (dist / path).resolve()
        if dist in candidate.parents and candidate.is_file():
            ctype, _ = mimetypes.guess_type(str(candidate))
            return FileResponse(open(candidate, 'rb'), content_type=ctype or 'application/octet-stream')
        # Unknown asset path -> SPA index
    index = dist / 'index.html'
    return FileResponse(open(index, 'rb'), content_type='text/html; charset=utf-8')
