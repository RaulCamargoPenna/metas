
from rest_framework.generics import ListAPIView
from rest_framework.pagination import CursorPagination
from rest_framework.response import Response
from rest_framework.views import APIView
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
    
    def get(self, request):

        instance = IAAnalyzes()
        content, status = instance.analize_user_goals(user_id=request.user.pk)
                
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
        return Conversation.objects.filter(user_id=self.request.user.pk) #.order_by('-created_at')
    
    # def get_last_message(self, last_message_id, queryset):
    #     return queryset.get(id=last_message_id)
    
    # def get(self, request):
    #     last_message_id = request.query_params.get("last_message_id")
        
    #     queryset = self.get_queryset()
        
    #     if last_message_id:
    #         instance = self.get_last_message(last_message_id=last_message_id, queryset=queryset)
    #         queryset = queryset.filter(created_at__lt=instance.created_at)
            
    #     results = self.serializer_class(queryset[:10], many=True)
        
    #     return Response({"messages": results.data[::-1]}, status=200)
    
    
class IAChatView(APIView):
    
    def post(self, request):
        user_message = request.data.get("message")
        
        if not user_message:
            return Response({'detail': 'Please, send a valid message'}, status=400)
            
        instance = IAAnalyzes()
        content, status = instance.ai_chat(user_id=request.user.pk, user_message=user_message)
                
        return Response({"detail": content}, status=status)
    
class IAChatStream(APIView):
    def post(self, request):
        user_message = request.data.get("message")
        
        if not user_message:
            return Response({'detail': 'Please, send a valid message'}, status=400)
        
        instance = IAAnalyzes()
        stream = instance.ai_chat_stream(user_id=request.user.pk, user_message=user_message)

        return StreamingHttpResponse(stream, content_type='application/x-ndjson')
