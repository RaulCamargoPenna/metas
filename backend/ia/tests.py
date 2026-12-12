import json
from unittest.mock import MagicMock, patch

from django.test import TestCase
from langchain_core.messages import AIMessage

from accounts.models import CustomUser
from goals.models import Goals, Tasks
from ia.models import Conversation
from ia.services.ia_calls import IAAnalyzes, list_free_models_openrouter


class IACallTest(TestCase):
    
    def setUp(self):
        self.call_instance = IAAnalyzes()
        self.user = CustomUser.objects.create(username='Test', password='M1234578@!')
        self.user.set_password('M1234578@!')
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
                        "progress_analyses": "You have 1 concluded goal.",
                        "suggested_goals": ["Goal A", "Goal B", "Goal C"]
                    },
                    "id": "call_2"
                }
            ]
        )
        
        mock_invoke.side_effect = [tool_calling, ai_response]
        
        content, status = self.call_instance.analize_user_goals(user_id=self.user.pk)
        
        self.assertEqual(status, 200)
        self.assertIn('progress_analyses', content)
        self.assertIn('suggested_goals', content)
        self.assertEqual(mock_invoke.call_count, 2) # This is because the agent calls the model twice, one to decide the tool and other to give the response.

    def test_stream_chat_ia(self):
        words = ["Hello", "!", "It", "seems", "you", "have", "some", "goals", "."]
        fake_messages = MagicMock()
        fake_messages.text = words
        
        fake_stream = MagicMock()
        fake_stream.interleave.return_value = [("messages", fake_messages)]
        fake_stream.output = {"messages": [AIMessage(content="Hello! It seems you have some goals.")]}
        
        with patch('ia.services.ia_calls.ChatOpenAI'), patch('ia.services.ia_calls.create_agent') as mock_create_agent:
            mock_create_agent.return_value.stream_events.return_value = fake_stream
            
            events = list(self.call_instance.ai_chat_stream(user_id=self.user.pk, user_message='Hello!'))
            last_event = json.loads(events[-1])
            
        self.assertTrue(
            Conversation.objects.filter(
                user=self.user,
                role='HUMAN',
                message='Hello!'
            ).exists()
        )
        
        self.assertTrue(
            Conversation.objects.filter(
                user=self.user,
                role='AI',
                message='Hello! It seems you have some goals.'
            ).exists()
        )
        
        
        for index, word in enumerate(words):
            json_loaded = json.loads(events[index])
            self.assertEqual(json_loaded['type'], 'text')
            self.assertEqual(json_loaded['detail'], word)
        
        self.assertEqual('done', last_event['type'])
        self.assertEqual('Hello! It seems you have some goals.', last_event['detail'])
        self.assertEqual(len(events), 10)
        
    def test_stream_chat_ia_with_list(self):
        words = ["Hello", "!", "It", "seems", "you", "have", "some", "goals", "."]
        fake_messages = MagicMock()
        fake_messages.text = words
        
        fake_stream = MagicMock()
        fake_stream.interleave.return_value = [("messages", fake_messages)]
        fake_stream.output = {"messages": [AIMessage(content=[{"type": "text", "text": 'Hello! It seems you have some goals.', "index": 0}])]}
        
        with patch('ia.services.ia_calls.ChatOpenAI'), patch('ia.services.ia_calls.create_agent') as mock_create_agent:
            mock_create_agent.return_value.stream_events.return_value = fake_stream
            
            events = list(self.call_instance.ai_chat_stream(user_id=self.user.pk, user_message='Hello!'))
            last_event = json.loads(events[-1])
            
        self.assertTrue(
            Conversation.objects.filter(
                user=self.user,
                role='HUMAN',
                message='Hello!'
            ).exists()
        )
        
        self.assertTrue(
            Conversation.objects.filter(
                user=self.user,
                role='AI',
                message='Hello! It seems you have some goals.'
            ).exists()
        )
        
        for index, word in enumerate(words):
            json_loaded = json.loads(events[index])
            self.assertEqual(json_loaded['type'], 'text')
            self.assertEqual(json_loaded['detail'], word)
        
        self.assertEqual('done', last_event['type'])
        self.assertEqual('Hello! It seems you have some goals.', last_event['detail'])
        self.assertEqual(len(events), 10)