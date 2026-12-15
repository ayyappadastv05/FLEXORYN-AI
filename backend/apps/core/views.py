from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .permissions import IsAdmin, ROLE_PERMISSIONS


class HealthView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = 'public'

    def get(self, request):
        from django.db import connection
        with connection.cursor() as c:
            c.execute('SELECT 1')
        return Response({'status': 'ok'})


class PermissionMatrixView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        return Response({'roles': ['client', 'trainer', 'maintenance', 'admin'],
                         'rows': [{'capability': c, 'access': a} for c, a in ROLE_PERMISSIONS]})
