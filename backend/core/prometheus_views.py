from django_prometheus.exports import ExportToDjangoView
from rest_framework.authentication import BasicAuthentication, TokenAuthentication
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
)
from rest_framework.permissions import IsAdminUser


@api_view(['GET'])
@permission_classes([IsAdminUser])
def protected_metrics_view(request):
    return ExportToDjangoView(request)