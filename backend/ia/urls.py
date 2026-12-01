from django.urls import path
from ia.views import IAInsightsView

app_name = 'ia'

urlpatterns = [
    path('ia/insights', IAInsightsView.as_view(), name='ia_insights')
]