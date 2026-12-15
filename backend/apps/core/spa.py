"""Serve the built web app (frontend/dist) from the same server as the API.

Why: one address for everything means no CORS set-up and no API address to type in. The Docker image builds the web app
and puts it in FRONTEND_DIST; when that folder has an index.html this module is switched on (see fitnexa/urls.py).
WhiteNoise serves the hashed files in /assets/ with long cache headers; every other page address (/client/home-workout ...)
gets index.html so the browser router can take over. API, admin and file addresses are never answered with index.html.
"""
from pathlib import Path

from django.conf import settings
from django.http import FileResponse, Http404, HttpResponse

NO_FALLBACK = ('api/', 'django-admin/', 'static/', 'media/', 'assets/')


def frontend_ready():
    return bool(settings.FRONTEND_DIST) and (Path(settings.FRONTEND_DIST) / 'index.html').is_file()


def index(request, path=''):
    if path.startswith(NO_FALLBACK):
        raise Http404()
    if request.method not in ('GET', 'HEAD'):
        return HttpResponse(status=405)
    f = Path(settings.FRONTEND_DIST) / 'index.html'
    resp = FileResponse(open(f, 'rb'), content_type='text/html; charset=utf-8')
    resp['Cache-Control'] = 'no-cache'      # the page itself must always be fresh; its /assets/ files are fingerprinted
    return resp
