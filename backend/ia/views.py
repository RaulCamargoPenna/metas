import os

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain.agents import create_agent
from rest_framework.response import Response
from rest_framework.views import APIView

from goals.models import Goals
from goals.services.goals_information import get_goals_information

load_dotenv()

class IAInsightsView(APIView):
    
    def get_queryset(self):
        qs = Goals.objects.filter(user=self.request.user).select_related("user").order_by('-created_at')
        
        return get_goals_information(qs, self.request)
    
    def treat_information(self, queryset):
        context = []
        for item in queryset:
            context.append({
                "name": item.name,
                "description": item.description,
                "created_at": item.created_at,
                "total_likes": item.total_likes,
                "tasks": [
                    {
                        "name": task.name,
                        "description": task.description,
                        "completed": task.completed,
                        "created_at": task.created_at,
                        "completed_at": task.completed_at
                    }
                    for task in item.tasks.all()
                ]
            })
        
        return context
    
    def get(self, request):
        qs = self.get_queryset()
        information = self.treat_information(queryset=qs)
        
        llm = ChatOpenAI(
            model="baidu/ernie-5.5-flash-preview:free",  # Ou outro modelo :free do OpenRouter
            api_key=os.getenv("OPEN_ROUTER_KEY"),
            base_url="https://openrouter.ai/api/v1",
            temperature=0.4,
        )
        system_prompt = """
        Você é um assistente de metas que deve analisar as informações a seguir e devolver
        uma analise das metas, progressos e likes. Basedo nas metas atuais você deve sugerir pelo
        menos 3 metas que complementam as atuais para ajudar o usuário.
        """
        
        resposta = llm.invoke([
            ("system", system_prompt),
            ("human", f"Aqui estão os dados das metas do usuário:\n{information}"),
        ])
        
        print(resposta.content)
                
        return Response({}, status=200)
        