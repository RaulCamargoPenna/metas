
from rest_framework.generics import ListAPIView
from rest_framework.pagination import CursorPagination
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.throttling import ScopedRateThrottle
from django.http import StreamingHttpResponse

from goals.models import Goals
from goals.services.goals_information import get_goals_information
from ia.models import Conversation
from ia.serializers import IAChatSerializer
from ia.services.ia_calls import IAAnalyzes, list_free_models_openrouter


class ListOpenRouterFreeModels(APIView):
    def get(self, request):
        
        results, status = list_free_models_openrouter()

        return Response(results, status=status)

class IAInsightsView(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'ia'
    
    def get(self, request):

        instance = IAAnalyzes()
        model = request.query_params.get("model")
        if not model:
            return Response({'detail': 'Please, select a valid model'}, status=400)
        content, status = instance.analize_user_goals(user_id=request.user.pk, model=model)
                
        return Response({"detail": content}, status=status)
    
class ChatCursorPagination(CursorPagination):
    page_size = 10
    ordering = ('-created_at', '-id')
    cursor_query_param = 'cursor'

    def get_paginated_response(self, data):
        return Response({
            'next': self.get_next_link(),
            'previous': self.get_previous_link(),
            'messages': data[::-1]
        })
        
class MessagesIAChat(ListAPIView):
    serializer_class = IAChatSerializer
    pagination_class = ChatCursorPagination

    def get_queryset(self):
        return Conversation.objects.filter(user_id=self.request.user.pk)
    
class IAChatView(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'ia'
    
    def post(self, request):
        user_message = request.data.get("message")
        model = request.data.get("model")
        
        if not user_message:
            return Response({'detail': 'Please, send a valid message'}, status=400)
            
        instance = IAAnalyzes()
        content, status = instance.ai_chat(user_id=request.user.pk, user_message=user_message, model=model)
                
        return Response({"detail": content}, status=status)
    
class IAChatStream(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'ia'
    def post(self, request):
        user_message = request.data.get("message")
        model = request.data.get("model")
        
        if not user_message:
            return Response({'detail': 'Please, send a valid message'}, status=400)
        
        instance = IAAnalyzes()
        stream = instance.ai_chat_stream(user_id=request.user.pk, user_message=user_message, model=model)

        response = StreamingHttpResponse(stream, content_type='application/x-ndjson')
        response['Cache-Control'] = 'no-cache, no-transform'
        response['X-Accel-Buffering'] = 'no'
        return response
