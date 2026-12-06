from django.urls import path

from ia.views import (
    IAChatStream,
    IAChatView,
    IAInsightsView,
    ListOpenRouterFreeModels,
    MessagesIAChat,
)

app_name = 'ia'

urlpatterns = [
    path('ia/models', ListOpenRouterFreeModels.as_view(), name='ia_models'),
    path('ia/insights', IAInsightsView.as_view(), name='ia_insights'),
    path('chat/messages', MessagesIAChat.as_view(), name='chat_messages'),
    path('chat/ia', IAChatView.as_view(), name='chat_ia'),
    path('chat/ia/stream', IAChatStream.as_view(), name='chat_ia_stream'),
]