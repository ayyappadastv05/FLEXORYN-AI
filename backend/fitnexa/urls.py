from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve as serve_file
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [path('api/', include('apps.core.urls'))]
if settings.DJANGO_ADMIN_ENABLED:      # the built-in site can show every table, so it is opt-in in production
    urlpatterns.insert(0, path('django-admin/', admin.site.urls))
# The API schema and Swagger page describe every endpoint, so they are off in production
# unless API_DOCS_ENABLED=true is set deliberately.
if settings.API_DOCS_ENABLED:
    urlpatterns += [
        path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
        path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='docs'),
    ]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
elif settings.SERVE_MEDIA:
    urlpatterns += [re_path(r'^media/(?P<path>.*)$', serve_file, {'document_root': settings.MEDIA_ROOT})]
# Single-server deployment: the built web app answers every other address (must stay last).
from apps.core import spa  # noqa: E402
if spa.frontend_ready():
    urlpatterns += [re_path(r'^(?P<path>.*)$', spa.index)]


def api_not_found(request, exception=None):
    """Unknown /api/ addresses answer in JSON like every other API error, not with Django's HTML page."""
    from django.http import HttpResponseNotFound, JsonResponse
    if request.path.startswith('/api/'):
        return JsonResponse({'detail': 'Not found.'}, status=404)
    return HttpResponseNotFound('Not found')


handler404 = api_not_found
