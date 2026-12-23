import json
from types import SimpleNamespace
from urllib.parse import urlsplit
from unittest.mock import MagicMock, patch

import httpx
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from langchain_core.messages import AIMessage
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import CustomUser
from goals.models import Comments, Goals, Likes, Tasks
from ia.models import Conversation
from ia.services.ia_calls import IAAnalyzes, list_free_models_openrouter
from ia.services.tools import UserContext, retrieve_chat_history, retrieve_comments_information, tool_goals_information


class IACallTest(TestCase):
    
    def setUp(self):
        models_patcher = patch(
            'ia.services.ia_calls.list_free_models_openrouter',
            return_value=({'teste': {}, 'modelo-teste': {}}, status.HTTP_200_OK),
        )
        self.mock_model_list = models_patcher.start()
        self.addCleanup(models_patcher.stop)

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
        
        content, status = self.call_instance.analize_user_goals(user_id=self.user.pk, model='teste')
        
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
            
            events = list(self.call_instance.ai_chat_stream(user_id=self.user.pk, user_message='Hello!', model='teste'))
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
            
            events = list(self.call_instance.ai_chat_stream(user_id=self.user.pk, user_message='Hello!', model='teste'))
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

    def test_stream_chat_shows_tool_call_and_saves_response(self):
        fake_tool = MagicMock()
        fake_tool.tool_name = 'tool_goals_information'
        fake_stream = MagicMock()
        fake_stream.interleave.return_value = [('tool_calls', fake_tool)]
        fake_stream.output = {'messages': [AIMessage(content='Continue sua meta!')]}

        with patch('ia.services.ia_calls.ChatOpenAI'), patch('ia.services.ia_calls.create_agent') as mock_create_agent:
            mock_create_agent.return_value.stream_events.return_value = fake_stream
            events = [json.loads(item) for item in self.call_instance.ai_chat_stream(
                user_id=self.user.pk, user_message='Como está minha meta?', model='modelo-teste'
            )]

        self.assertEqual(events[0], {'type': 'tool', 'detail': 'tool_goals_information'})
        self.assertEqual(events[-1], {'type': 'done', 'detail': 'Continue sua meta!'})
        self.assertTrue(Conversation.objects.filter(user=self.user, role='AI', message='Continue sua meta!').exists())
        self.assertEqual(mock_create_agent.call_args.kwargs['context_schema'], UserContext)
        self.assertEqual(len(mock_create_agent.call_args.kwargs['middleware']), 1)

    def test_stream_chat_returns_provider_error_event(self):
        with patch('ia.services.ia_calls.criar_llm', side_effect=httpx.HTTPError('Erro de teste')):
            events = [json.loads(item) for item in self.call_instance.ai_chat_stream(
                user_id=self.user.pk, user_message='Olá', model='modelo-teste'
            )]

        self.assertEqual(events, [{'type': 'error', 'detail': 'Erro de teste'}])
        self.assertTrue(Conversation.objects.filter(user=self.user, role='HUMAN', message='Olá').exists())
        self.assertFalse(Conversation.objects.filter(user=self.user, role='AI').exists())

    def test_regular_chat_saves_both_messages(self):
        with patch('ia.services.ia_calls.ChatOpenAI'), patch('ia.services.ia_calls.create_agent') as mock_create_agent:
            mock_create_agent.return_value.invoke.return_value = {
                'messages': [AIMessage(content='Você concluiu uma tarefa.')]
            }
            content, code = self.call_instance.ai_chat(
                user_id=self.user.pk, user_message='Meu progresso?', model='modelo-teste'
            )

        self.assertEqual(code, status.HTTP_200_OK)
        self.assertEqual(content['resposta'], 'Você concluiu uma tarefa.')
        self.assertEqual(Conversation.objects.filter(user=self.user).count(), 2)
        self.assertEqual(mock_create_agent.call_args.kwargs['context_schema'], UserContext)
        self.assertEqual(mock_create_agent.return_value.invoke.call_args.kwargs['context'].user_id, self.user.pk)

    def test_validate_model_accepts_model_from_free_list(self):
        self.call_instance.validate_model(model='modelo-teste')

        self.mock_model_list.assert_called_once_with()

    def test_validate_model_rejects_model_outside_free_list(self):
        with self.assertRaises(ValueError) as caught:
            self.call_instance.validate_model(model='modelo-pago')

        self.assertEqual(caught.exception.args[0], {'detail': 'The model selected is not on the list'})

    def test_validate_model_reports_model_list_failure(self):
        self.mock_model_list.return_value = ({'erro': 'Falha no OpenRouter'}, status.HTTP_400_BAD_REQUEST)

        with self.assertRaises(ValueError) as caught:
            self.call_instance.validate_model(model='modelo-teste')

        self.assertEqual(caught.exception.args[0], {'detail': 'Something went wrong calling the free models list.'})

    def test_invalid_model_stops_chat_before_saving_messages(self):
        with patch('ia.services.ia_calls.criar_llm') as mock_llm:
            with self.assertRaises(ValueError):
                self.call_instance.ai_chat(user_id=self.user.pk, user_message='Olá', model='modelo-pago')

        mock_llm.assert_not_called()
        self.assertFalse(Conversation.objects.filter(user=self.user).exists())

    @patch('ia.services.ia_calls.requests.get')
    def test_model_list_keeps_only_free_models_with_tools(self, mock_get):
        mock_get.return_value.json.return_value = {'data': [
            {'id': 'modelo/com-tools:free', 'name': 'Com tools', 'supported_parameters': ['tools']},
            {'id': 'modelo/sem-tools:free', 'name': 'Sem tools', 'supported_parameters': []},
            {'id': 'modelo/pago', 'name': 'Pago', 'supported_parameters': ['tools']},
        ]}

        models, code = list_free_models_openrouter()

        self.assertEqual(code, status.HTTP_200_OK)
        self.assertEqual(list(models), ['modelo/com-tools:free'])
        mock_get.return_value.raise_for_status.assert_called_once()


class IAToolsTest(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create(username='Test')
        self.other_user = CustomUser.objects.create(username='Test-2')
        self.goal = Goals.objects.create(user=self.user, name='Minha meta', description='Descrição')
        self.other_goal = Goals.objects.create(user=self.other_user, name='Meta alheia', description='Privada')
        Tasks.objects.create(goal=self.goal, name='Minha tarefa', description='Teste', completed=True)
        Likes.objects.create(goal=self.goal, user=self.other_user)
        Comments.objects.create(goal=self.goal, user=self.other_user, comment='Bom progresso')
        Comments.objects.create(goal=self.other_goal, user=self.user, comment='Não deve aparecer')
        self.runtime = SimpleNamespace(context=UserContext(user_id=self.user.pk))

    def test_goals_tool_returns_only_authenticated_users_goals(self):
        result = tool_goals_information.func(runtime=self.runtime)

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['name'], 'Minha meta')
        self.assertEqual(result[0]['total_likes'], 1)
        self.assertEqual(result[0]['tasks'][0]['name'], 'Minha tarefa')

    def test_comments_tool_returns_only_authenticated_users_goals(self):
        result = retrieve_comments_information.func(runtime=self.runtime)

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['goal'], 'Minha meta')
        self.assertEqual(result[0]['comments'], ['Bom progresso'])

    def test_history_tool_limits_and_isolates_messages(self):
        Conversation.objects.create(user=self.user, role='HUMAN', message='Primeira')
        Conversation.objects.create(user=self.user, role='AI', message='Segunda')
        Conversation.objects.create(user=self.other_user, role='HUMAN', message='Mensagem alheia')

        result = retrieve_chat_history.func(runtime=self.runtime, messages_qnt=1)

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['message'], 'Segunda')

    def test_tools_return_empty_results_for_user_without_goals(self):
        runtime = SimpleNamespace(context=UserContext(user_id=99999))

        self.assertEqual(tool_goals_information.func(runtime=runtime), [])
        self.assertEqual(retrieve_comments_information.func(runtime=runtime), [])
        self.assertEqual(retrieve_chat_history.func(runtime=runtime), [])


class IAViewsTest(APITestCase):
    def setUp(self):
        cache.clear()
        self.user = CustomUser.objects.create_user(username='Test', password='M1234578@!')
        self.other_user = CustomUser.objects.create_user(username='Test-2', password='M1234578@!')
        login = self.client.post(reverse('accounts:token_obtain_pair'), {
            'username': 'Test', 'password': 'M1234578@!'
        })
        self.headers = {'Authorization': f'Bearer {login.json().get("access")}' }

    def test_insights_view_passes_user_and_model(self):
        result = {'progress_analyses': 'Progresso', 'suggested_goals': ['A', 'B', 'C']}
        with patch('ia.views.IAAnalyzes.analize_user_goals', return_value=(result, 200)) as mocked:
            response = self.client.get(reverse('ia:ia_insights'), {'model': 'modelo-teste'}, headers=self.headers)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json()['detail'], result)
        mocked.assert_called_once_with(user_id=self.user.pk, model='modelo-teste')

    def test_insights_view_requires_model(self):
        response = self.client.get(reverse('ia:ia_insights'), headers=self.headers)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_models_view_returns_service_result(self):
        models = {'modelo-teste:free': {'name': 'Modelo teste'}}
        with patch('ia.views.list_free_models_openrouter', return_value=(models, 200)):
            response = self.client.get(reverse('ia:ia_models'), headers=self.headers)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json(), models)

    def test_chat_history_view_isolates_users(self):
        Conversation.objects.create(user=self.user, role='HUMAN', message='Minha mensagem')
        Conversation.objects.create(user=self.other_user, role='HUMAN', message='Mensagem alheia')

        response = self.client.get(reverse('ia:chat_messages'), headers=self.headers)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.json()['messages']), 1)
        self.assertEqual(response.json()['messages'][0]['message'], 'Minha mensagem')

    def test_chat_history_view_loads_older_page_without_duplicates(self):
        for number in range(12):
            Conversation.objects.create(user=self.user, role='HUMAN', message=f'Mensagem {number}')

        first_page = self.client.get(reverse('ia:chat_messages'), headers=self.headers)
        next_url = first_page.json()['next']
        parsed_url = urlsplit(next_url)
        second_page = self.client.get(
            f'{parsed_url.path}?{parsed_url.query}', headers=self.headers
        )

        first_messages = first_page.json()['messages']
        second_messages = second_page.json()['messages']
        self.assertEqual(first_page.status_code, status.HTTP_200_OK)
        self.assertEqual(second_page.status_code, status.HTTP_200_OK)
        self.assertEqual(len(first_messages), 10)
        self.assertEqual(len(second_messages), 2)
        self.assertFalse({item['id'] for item in first_messages} & {item['id'] for item in second_messages})

    def test_chat_stream_view_passes_user_message_and_model(self):
        with patch('ia.views.IAAnalyzes.ai_chat_stream', return_value=iter(['{"type":"done","detail":"Olá"}\n'])) as mocked:
            response = self.client.post(
                reverse('ia:chat_ia_stream'),
                {'message': 'Oi', 'model': 'modelo-teste'},
                headers=self.headers, format='json'
            )
            events = b''.join(response.streaming_content).decode()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response['Content-Type'], 'application/x-ndjson')
        self.assertEqual(response['Cache-Control'], 'no-cache, no-transform')
        self.assertEqual(response['X-Accel-Buffering'], 'no')
        self.assertEqual(json.loads(events)['type'], 'done')
        mocked.assert_called_once_with(user_id=self.user.pk, user_message='Oi', model='modelo-teste')

    def test_chat_stream_view_requires_message(self):
        response = self.client.post(
            reverse('ia:chat_ia_stream'), {'model': 'modelo-teste'},
            headers=self.headers, format='json'
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_chat_stream_view_yields_first_chunk_before_finishing(self):
        state = {'finished': False}

        def fake_stream():
            yield '{"type":"text","detail":"Olá"}\n'
            state['finished'] = True
            yield '{"type":"done","detail":"Olá"}\n'

        with patch('ia.views.IAAnalyzes.ai_chat_stream', return_value=fake_stream()):
            response = self.client.post(
                reverse('ia:chat_ia_stream'),
                {'message': 'Oi', 'model': 'modelo-teste'},
                headers=self.headers, format='json'
            )
            chunks = iter(response.streaming_content)
            first = next(chunks)

            self.assertEqual(json.loads(first)['type'], 'text')
            self.assertFalse(state['finished'])
            self.assertEqual(json.loads(next(chunks))['type'], 'done')
            self.assertTrue(state['finished'])

    def test_regular_chat_view_passes_user_message_and_model(self):
        with patch('ia.views.IAAnalyzes.ai_chat', return_value=({'resposta': 'Olá'}, 200)) as mocked:
            response = self.client.post(
                reverse('ia:chat_ia'), {'message': 'Oi', 'model': 'modelo-teste'},
                headers=self.headers, format='json'
            )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json()['detail']['resposta'], 'Olá')
        mocked.assert_called_once_with(user_id=self.user.pk, user_message='Oi', model='modelo-teste')
