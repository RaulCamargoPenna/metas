import json
from unittest.mock import MagicMock, patch

from django.test import TestCase
from langchain_core.messages import AIMessage

from accounts.models import CustomUser
from goals.models import Goals, Tasks
from ia.services.ia_calls import IAAnalyzes, list_free_models_openrouter


class IACallTest(TestCase):
    
    def setUp(self):
        self.call_instance = IAAnalyzes()
        self.user = CustomUser.objects.create(username='Test', password='1234')
        self.user.set_password('1234')
        self.user.save()
        self.goal = Goals.objects.create(name='Meta teste', description='Meta teste', user=self.user)
        self.task_goal = Tasks.objects.create(name='Tarefa', goal=self.goal, description='teste', completed=True)
    
    @patch("ia.services.ia_calls.ChatOpenAI.invoke")
    def test_analize_user_goals(self, mock_invoke):
        
        # Primeiro eu mocko a chamada da tool
        tool_calling = AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "tools_goals_information",
                    "args": {"user_id": self.user.pk},
                    "id": "teste"
                }
            ]
        )
        
        ai_response = AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "InsightOutput",
                    "args": {
                        "analise_progresso": "Você tem 1 meta concluída.",
                        "metas_sugeridas": ["Meta A", "Meta B", "Meta C"]
                    },
                    "id": "call_2"
                }
            ]
        )
        
        mock_invoke.side_effect = [tool_calling, ai_response]
        
        content, status = self.call_instance.analize_user_goals(user_id=self.user.pk)
        
        self.assertEqual(status, 200)
        self.assertIn('analise_progresso', content)
        self.assertIn('metas_sugeridas', content)
        self.assertEqual(mock_invoke.call_count, 2) # This is because the agent calls the model twice, one to decide the tool and other to give the response.