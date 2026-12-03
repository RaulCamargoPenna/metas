
from rest_framework.response import Response
from rest_framework.views import APIView

from goals.models import Goals
from goals.services.goals_information import get_goals_information

from ia.services.ia_calls import list_free_models_openrouter, IAAnalyzes


class ListOpenRouterFreeModels(APIView):
    def get(self, request):
        
        results, status = list_free_models_openrouter()

        return Response(results, status=status)

class IAInsightsView(APIView):
    
    def get(self, request):

        instance = IAAnalyzes()
        content, status = instance.analize_user_goals(user_id=request.user.pk)
                
        return Response({"detail": content}, status=status)
        
