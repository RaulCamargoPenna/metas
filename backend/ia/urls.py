from django.urls import path
from ia.views import IAInsightsView, ListOpenRouterFreeModels

app_name = 'ia'

urlpatterns = [
    path('ia/models', ListOpenRouterFreeModels.as_view(), name='ia_models'),
    path('ia/insights', IAInsightsView.as_view(), name='ia_insights'),
]