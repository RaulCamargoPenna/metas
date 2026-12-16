import json
import uuid

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import CustomUser, Notifications
from goals.models import Goals, Tasks, Likes, Comments
from goals.serializers import GoalsSerializer, PublicGoalsSerializer
from django.core.cache import cache


class UserGoalsTestCase(TestCase):
    
    def setUp(self):
        cache.clear()
        self.user = CustomUser.objects.create(username='Test', password='1234')
        self.goal = Goals.objects.create(name='Meta teste', description='Meta teste', user=self.user)
        self.task_goal = Tasks.objects.create(name='Tarefa', goal=self.goal, description='teste')
        
        self.user_2 = CustomUser.objects.create(username='Test-2', password='1234')
        self.goal_2 = Goals.objects.create(name='Meta teste', description='Meta teste', user=self.user_2)
        self.task_goal_2 = Tasks.objects.create(name='Tarefa', goal=self.goal_2, description='teste')
        
    def test_relations(self):
        """
            Testa integridadae dos relacionamentos.
        """
        user = CustomUser.objects.get(username='Test')
        task_user_1 = Tasks.objects.get(id=self.task_goal.pk)
        
        self.assertEqual(user, task_user_1.goal.user)
        
        user_2 = CustomUser.objects.get(username='Test-2')
        task_user_2 = Tasks.objects.get(id=self.task_goal_2.pk)
        
        self.assertEqual(user_2, task_user_2.goal.user)
        
    def test_cascade_effect(self):
        """
            Testa o caso de modelo CASCATA para exclusão
        """
        user_pk = self.user.pk
        self.user.delete()
        self.assertEqual(Goals.objects.filter(user_id=user_pk).count(), 0)
        self.assertEqual(Tasks.objects.filter(goal__user_id=user_pk).count(), 0)
        
        self.assertEqual(Goals.objects.filter(user_id=self.user_2).count(), 1)
        self.assertEqual(Tasks.objects.filter(goal__user_id=self.user_2).count(), 1)
        
class GoalsEndpointTest(APITestCase):
    
    def setUp(self):
        cache.clear()
        self.user = CustomUser.objects.create(username='Test', password='1234')
        self.user.set_password('1234')
        self.user.save()
        self.goal = Goals.objects.create(name='Meta teste', description='Meta teste', user=self.user, public=True)
        self.task_goal = Tasks.objects.create(name='Tarefa', goal=self.goal, description='teste')
        
        self.user_2 = CustomUser.objects.create(username='Test-2', password='1234')
        self.user_2.set_password('1234')
        self.user_2.save()
        self.goal_2 = Goals.objects.create(name='Meta teste', description='Meta teste', user=self.user_2, public=True)
        self.task_goal_2 = Tasks.objects.create(name='Tarefa', goal=self.goal_2, description='teste')
    
    def test_create_goal(self):
        auth_url = reverse("accounts:token_obtain_pair")
        login = self.client.post(auth_url, {'username': 'Test', 'password': '1234'})
        
        url = reverse('goals:goals')
        data = {'name': 'testex', 'description': 'testex'}
        
        post_response = self.client.post(
            url,
            data=data,
            headers={
                "Authorization": f"Bearer {login.json().get('access')}"
            },
            format='json'
        )
        self.assertEqual(post_response.status_code, status.HTTP_201_CREATED) 
    
    def test_whithout_auth(self):
        url = reverse('goals:goals')
        response = self.client.get(url, {})
        
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        
        data = {'name': 'teste', 'description': 'teste'}
        
        post_response = self.client.post(url, data)
        
        self.assertEqual(post_response.status_code, status.HTTP_401_UNAUTHORIZED) 
        
    def test_list_gols(self):        
        auth_url = reverse("accounts:token_obtain_pair")
        login = self.client.post(auth_url, {'username': 'Test', 'password': '1234'})

        url = reverse('goals:goals')
        response = self.client.get(
            url, 
            headers={
                "Authorization": f"Bearer {login.json().get('access')}"
            }
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.json().get('results')), 1)
        
    def test_block_update_goals_user(self):
        auth_url = reverse("accounts:token_obtain_pair")
        login = self.client.post(auth_url, {'username': 'Test', 'password': '1234'})
        
        url = reverse('goals:goals_details', kwargs={"pk": str(self.goal.pk)})
        response = self.client.patch(
            path=url,
            data={
                "user": self.user_2.pk
            },
            headers={
                "Authorization": f"Bearer {login.json().get("access")}"
            }
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue("user" in response.json())
    
    def test_unauthorized_request(self):
        auth_url = reverse("accounts:token_obtain_pair")
        login = self.client.post(auth_url, {'username': 'Test', 'password': '1234'})
        
        url = reverse('goals:goals_details', kwargs={"pk": str(self.goal_2.pk)})
        
        headers={
            "Authorization": f"Bearer {login.json().get("access")}"
        }
        
        get = self.client.get(url, headers=headers)
        patch = self.client.patch(
            path=url,
            data={
                "name": "editado pelo user A"
            },
            headers=headers
        )
        delete = self.client.delete(url, headers=headers)
        
        self.assertEqual(get.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(patch.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(delete.status_code, status.HTTP_404_NOT_FOUND)
        
    def test_update_status_task(self):
        login_url = reverse('accounts:token_obtain_pair')
        login_response = self.client.post(
            path=login_url,
            data={
                'username': 'Test',
                'password': '1234'
            },
            format='json'
        )
        
        headers = {
            'Authorization': f'Bearer {login_response.json().get("access")}'
        }
        
        url = reverse('goals:tasks_details', kwargs={"pk": self.task_goal.pk})
        response = self.client.patch(
            path=url,
            data={
                'completed': True
            },
            headers=headers,
            format='json'
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertNotEqual(response.json().get("completed_at"), None)
        
        response = self.client.patch(
            path=url,
            data={
                'completed': False
            },
            headers=headers,
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json().get("completed_at"), None)
        
    def test_create_goal_task_other_owner(self):
        login_url = reverse("accounts:token_obtain_pair")
        login_response = self.client.post(
            path=login_url,
            data={
                'username': 'Test',
                'password': '1234'
            },
            format='json'
        )
        
        url = reverse("goals:tasks")
        headers = {
            'Authorization': f'Bearer {login_response.json().get("access")}'
        }
        
        response = self.client.post(
            path=url,
            data={
                'name': 'test',
                'goal': self.goal_2.pk,
                'description': 'test'
            },
            headers=headers,
            format='json'
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
       
    def test_feed_public_goals(self):
        auth_url = reverse('accounts:token_obtain_pair')
        login = self.client.post(auth_url, {'username': 'Test', 'password': '1234'})
        
        url = reverse('goals:feed')
        response = self.client.get(
            url,
            headers={
                "Authorization": f"Bearer {login.json().get("access")}"
            }
        )
  
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        for item in response.json().get("results"):
            self.assertEqual(item.get("public"), True)
            self.assertEqual(item.get("total_likes"), 0)

    def test_update_goal_name_and_description(self):
        auth_url = reverse('accounts:token_obtain_pair')
        login = self.client.post(auth_url, {'username': 'Test', 'password': '1234'})
        url = reverse('goals:goals_details', kwargs={'pk': self.goal.pk})

        response = self.client.patch(
            url,
            {'name': 'Nova meta', 'description': 'Nova descrição'},
            headers={'Authorization': f'Bearer {login.json().get("access")}'},
            format='json'
        )

        self.goal.refresh_from_db()
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.goal.name, 'Nova meta')
        self.assertEqual(self.goal.description, 'Nova descrição')

    def test_delete_own_goal_and_tasks(self):
        auth_url = reverse('accounts:token_obtain_pair')
        login = self.client.post(auth_url, {'username': 'Test', 'password': '1234'})
        url = reverse('goals:goals_details', kwargs={'pk': self.goal.pk})

        response = self.client.delete(
            url,
            headers={'Authorization': f'Bearer {login.json().get("access")}'},
        )

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Goals.objects.filter(pk=self.goal.pk).exists())
        self.assertFalse(Tasks.objects.filter(pk=self.task_goal.pk).exists())
        self.assertTrue(Goals.objects.filter(pk=self.goal_2.pk).exists())

    def test_create_completed_task_sets_completed_at(self):
        auth_url = reverse('accounts:token_obtain_pair')
        login = self.client.post(auth_url, {'username': 'Test', 'password': '1234'})
        url = reverse('goals:tasks')

        response = self.client.post(
            url,
            {'name': 'Já concluída', 'description': 'Teste', 'goal': self.goal.pk, 'completed': True},
            headers={'Authorization': f'Bearer {login.json().get("access")}'},
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.json().get('completed'))
        self.assertIsNotNone(response.json().get('completed_at'))
        self.assertIsNotNone(Tasks.objects.get(pk=response.json().get('id')).completed_at)

    def test_delete_own_task(self):
        auth_url = reverse('accounts:token_obtain_pair')
        login = self.client.post(auth_url, {'username': 'Test', 'password': '1234'})
        url = reverse('goals:tasks_details', kwargs={'pk': self.task_goal.pk})

        response = self.client.delete(
            url,
            headers={'Authorization': f'Bearer {login.json().get("access")}'},
        )

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Tasks.objects.filter(pk=self.task_goal.pk).exists())
        self.assertTrue(Tasks.objects.filter(pk=self.task_goal_2.pk).exists())

    def test_cannot_edit_or_delete_other_users_task(self):
        auth_url = reverse('accounts:token_obtain_pair')
        login = self.client.post(auth_url, {'username': 'Test', 'password': '1234'})
        url = reverse('goals:tasks_details', kwargs={'pk': self.task_goal_2.pk})
        headers = {'Authorization': f'Bearer {login.json().get("access")}' }

        patch_response = self.client.patch(url, {'name': 'Alterada'}, headers=headers, format='json')
        delete_response = self.client.delete(url, headers=headers)

        self.assertEqual(patch_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(delete_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(Tasks.objects.get(pk=self.task_goal_2.pk).name, 'Tarefa')
        
class GoalProgressTest(TestCase):

    def setUp(self):
        cache.clear()
        self.user = CustomUser.objects.create(username='Test', password='1234')
        self.user.set_password('1234')
        self.user.save()
        self.goal = Goals.objects.create(name='Meta teste', description='Meta teste', user=self.user)
        self.task_goal = Tasks.objects.create(name='Tarefa', goal=self.goal, description='teste', completed=True)
        self.goal_2 = Goals.objects.create(name='Meta teste 2', description='Meta teste', user=self.user)
        
    def test_progress(self):
        serializer = GoalsSerializer
        goal_1 = serializer(self.goal).data
        
        self.assertEqual(goal_1['progress'], 100.0)
        
        goal_2 = serializer(self.goal_2).data
        
        self.assertEqual(goal_2['progress'], 0.0)
        
class LikesCommentsEndpointTest(TestCase):
    
    def setUp(self):
        cache.clear()
        self.user = CustomUser.objects.create(username='Test', password='1234')
        self.user.set_password('1234')
        self.user.save()
        self.goal = Goals.objects.create(name='Meta teste', description='Meta teste', user=self.user, public=True)
        self.private_goal = Goals.objects.create(name='Meta teste 2', description='Meta teste 2', user=self.user, public=False)
        
        self.user_2 = CustomUser.objects.create(username='Test-2', password='1234')
        self.user_2.set_password('1234')
        self.user_2.save()
    
    def test_like_goal(self):
        auth_url = reverse("accounts:token_obtain_pair")
        login = self.client.post(auth_url, {'username': 'Test-2', 'password': '1234'})

        url = reverse('goals:like', kwargs={"pk": self.goal.pk})
        response = self.client.post(
            url, 
            headers={
                "Authorization": f"Bearer {login.json().get('access')}"
            }
        )
        
        self.assertEqual(response.status_code, 201)
        
        
        self.assertEqual(Likes.objects.filter(goal=self.goal).count(), 1)
        
        self.assertEqual(Notifications.objects.filter(user=self.user.pk).count(), 1)
        self.assertEqual(Notifications.objects.get(user=self.user.pk).description, 'Test-2 liked your goal Meta teste')
    
    def test_like_goal_already_liked(self):
        Likes.objects.create(user=self.user_2, goal=self.goal)
        
        auth_url = reverse("accounts:token_obtain_pair")
        login = self.client.post(auth_url, {'username': 'Test-2', 'password': '1234'})

        url = reverse('goals:like', kwargs={"pk": self.goal.pk})
        response = self.client.post(
            url, 
            headers={
                "Authorization": f"Bearer {login.json().get('access')}"
            }
        )
        
        self.assertEqual(response.status_code, 400)
    
    def test_comment_goal(self):
        Likes.objects.create(user=self.user_2, goal=self.goal)
        
        auth_url = reverse("accounts:token_obtain_pair")
        login = self.client.post(auth_url, {'username': 'Test-2', 'password': '1234'})

        url = reverse('goals:public_comment')
        response = self.client.post(
            url, 
            headers={
                "Authorization": f"Bearer {login.json().get('access')}"
            },
            data={
                "goal": self.goal.pk,
                "comment": 'Test comment'
            }
        )

        self.assertEqual(response.status_code, 201)
        
        self.assertEqual(Notifications.objects.filter(user=self.user.pk).count(), 1)
        self.assertEqual(Notifications.objects.get(user=self.user.pk).description, 'Test-2 commented your goal Meta teste')
        
    def test_comment_private_goal(self):
        Likes.objects.create(user=self.user_2, goal=self.goal)
        
        auth_url = reverse("accounts:token_obtain_pair")
        login = self.client.post(auth_url, {'username': 'Test-2', 'password': '1234'})

        url = reverse('goals:public_comment')
        response = self.client.post(
            url, 
            headers={
                "Authorization": f"Bearer {login.json().get('access')}"
            },
            data={
                "goal": self.private_goal.pk,
                "comment": 'Test comment'
            }
        )
        
        self.assertEqual(response.status_code, 404)

    def test_remove_like_goal(self):
        auth_url = reverse("accounts:token_obtain_pair")
        login = self.client.post(auth_url, {'username': 'Test', 'password': '1234'})

        url = reverse('goals:like', kwargs={"pk": self.goal.pk})
        response = self.client.post(
            url, 
            headers={
                "Authorization": f"Bearer {login.json().get('access')}"
            }
        )

        self.assertEqual(response.status_code, 201)
        
        url = reverse('goals:like', kwargs={"pk": self.goal.pk})
        response = self.client.delete(
            url, 
            headers={
                "Authorization": f"Bearer {login.json().get('access')}"
            }
        )

        self.assertEqual(response.status_code, 204)

    def test_comment_owner_can_edit_and_delete_comment(self):
        comment = Comments.objects.create(user=self.user_2, goal=self.goal, comment='Primeiro texto')
        login = self.client.post(reverse('accounts:token_obtain_pair'), {'username': 'Test-2', 'password': '1234'})
        headers = {'Authorization': f'Bearer {login.json().get("access")}' }
        url = reverse('goals:public_comment_details', kwargs={'pk': comment.pk})

        patch_response = self.client.patch(
            url, json.dumps({'comment': 'Texto editado'}),
            headers=headers, content_type='application/json'
        )
        self.assertEqual(patch_response.status_code, status.HTTP_200_OK)
        self.assertEqual(Comments.objects.get(pk=comment.pk).comment, 'Texto editado')

        delete_response = self.client.delete(url, headers=headers)
        self.assertEqual(delete_response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Comments.objects.filter(pk=comment.pk).exists())

    def test_other_user_cannot_edit_or_delete_comment(self):
        comment = Comments.objects.create(user=self.user_2, goal=self.goal, comment='Texto privado do autor')
        login = self.client.post(reverse('accounts:token_obtain_pair'), {'username': 'Test', 'password': '1234'})
        headers = {'Authorization': f'Bearer {login.json().get("access")}' }
        url = reverse('goals:public_comment_details', kwargs={'pk': comment.pk})

        patch_response = self.client.patch(
            url, json.dumps({'comment': 'Alterado'}),
            headers=headers, content_type='application/json'
        )
        delete_response = self.client.delete(url, headers=headers)

        self.assertEqual(patch_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(delete_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(Comments.objects.get(pk=comment.pk).comment, 'Texto privado do autor')
        
class TestQuerys(APITestCase):
    def setUp(self):
        self.user = CustomUser.objects.create(username='Test', password='1234')
        self.user.set_password('1234')
        self.user.save()
        
        self.user_2 = CustomUser.objects.create(username='Test-2', password='1234')
        self.user_2.set_password('1234')
        self.user_2.save()
        
        auth_url = reverse("accounts:token_obtain_pair")
        login = self.client.post(auth_url, {'username': 'Test', 'password': '1234'})
        self.headers = {
            "Authorization": f"Bearer {login.json().get('access')}"
        }
        
    def create_goal(self, number, user):
        with self.captureOnCommitCallbacks(execute=True):
            url = reverse('goals:goals')
            data = {'name': f'Teste {number}', 'description': f'test {number}', 'public': True}
            
            post_response = self.client.post(
                url,
                data=data,
                headers=self.headers,
                format='json'
            )
            self.assertEqual(post_response.status_code, 201)

            url = reverse('goals:tasks')
            response = self.client.post(
                path=url,
                data={
                    'name': f'Task {number}',
                    'description': f'task {number}',
                    'goal': post_response.data.get("id")
                },
                headers=self.headers,
                format='json'
            )
            self.assertEqual(response.status_code, 201)

            url = reverse('goals:like', kwargs={"pk": post_response.data.get("id")})
            response = self.client.post(
                url, 
                headers=self.headers
            )

    def measure_queries(self, url):
        with CaptureQueriesContext(connection=connection) as queries:
            response = self.client.get(url, headers=self.headers)

        self.assertEqual(response.status_code, 200)
        return len(response.data['results']), len(queries)
        
    def test_feed_public_goals(self):
        url = reverse('goals:feed')
        
        self.create_goal(1, self.user)
        
        results_1, queries_1 = self.measure_queries(url=url)

        for i in range(2, 6):
            self.create_goal(i, self.user)
            
        results_5, queries_5 = self.measure_queries(url=url)

        self.assertEqual(results_1, 1)
        self.assertEqual(results_5, 5)
        
        self.assertEqual(queries_1, queries_5)
        
    def test_list_owners_goals(self):
        url = reverse('goals:goals')
        
        self.create_goal(1, self.user)
        
        results_1, queries_1 = self.measure_queries(url=url)

        for i in range(2, 6):
            self.create_goal(i, self.user)
            
        results_5, queries_5 = self.measure_queries(url=url)
        
        self.assertEqual(results_1, 1)
        self.assertEqual(results_5, 5)
        
        self.assertEqual(queries_1, queries_5)
        
    def test_cache_feed_public_goals(self):
        url = reverse('goals:feed')
        
        self.create_goal(1, self.user_2)
        
        results_1, queries = self.measure_queries(url=url)
        
        self.assertEqual(results_1, 1)
        
        results_2_cache, queries_cache = self.measure_queries(url=url)
    
        self.assertEqual(results_2_cache, 1)
        self.assertLess(queries_cache, queries)
