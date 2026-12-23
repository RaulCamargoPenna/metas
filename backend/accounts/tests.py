from django.db import IntegrityError, transaction
from django.urls import reverse
from django.core.cache import cache
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import CustomUser, Follow, Notifications


class AuthTestCases(APITestCase):
        
    def test_create_existent_username(self):
        
        CustomUser.objects.create(username='Test12', password='M1234578@!')
        
        url = reverse('accounts:register')
        data={"username": 'Test12', 'password': 'M1234578@!'}
        
        response = self.client.post(url, data, format='json')
       
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(CustomUser.objects.count(), 1)
        
    def test_create_user(self):
        
        url = reverse('accounts:register')
        data={"username": 'Test12', 'password': 'M1234578@!'}
        
        response = self.client.post(url, data, format='json')
       
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(CustomUser.objects.count(), 1)
        
    def test_generate_tokens(self):
        user = CustomUser.objects.create(username='Test12', password='M1234578@!')
        user.set_password("M1234578@!")
        user.save()

        url = reverse('accounts:token_obtain_pair')
        data = {"username": 'Test12', 'password': 'M1234578@!'}
        
        response = self.client.post(url, data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertContains(response, 'access')
        self.assertContains(response, 'refresh')
        
    def test_generate_new_tokens(self):
        user = CustomUser.objects.create(username='Test12', password='M1234578@!')
        user.set_password("M1234578@!")
        user.save()

        url = reverse('accounts:token_obtain_pair')
        data = {"username": 'Test12', 'password': 'M1234578@!'}
        
        response = self.client.post(url, data, format='json')
        
        refresh_url = reverse("accounts:token_refresh")
        data_refresh = {"refresh": response.json().get("refresh")}
        response_refresh = self.client.post(refresh_url, data_refresh, format='json')

        self.assertContains(response_refresh, 'access')
        
class NotificationsTest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = CustomUser.objects.create(username='Test', password='M1234578@!')
        cls.user.set_password('M1234578@!')
        cls.user.save()
        cls.notification = Notifications.objects.create(description='teste', user=cls.user)
        
        cls.user_2 = CustomUser.objects.create(username='Test-2', password='M1234578@!')
        cls.user_2.set_password('M1234578@!')
        cls.user_2.save()
        cls.notification_2 = Notifications.objects.create(description='teste', user=cls.user_2)
        
    def test_list_notifications(self):
        auth_url = reverse("accounts:token_obtain_pair")
        login = self.client.post(auth_url, {'username': 'Test', 'password': 'M1234578@!'})

        url = reverse('accounts:notifications')
        response = self.client.get(
            url, 
            headers={
                "Authorization": f"Bearer {login.json().get('access')}"
            }
        )

        self.assertEqual(response.status_code, 200)
        
        for item in response.json().get('results'):
            self.assertEqual(item.get("user"), self.user.pk)
            
    def test_update_notifications(self):
        auth_url = reverse("accounts:token_obtain_pair")
        login = self.client.post(auth_url, {'username': 'Test', 'password': 'M1234578@!'})

        url = reverse('accounts:notifications_update', kwargs={"pk": self.notification.pk})
        response = self.client.patch(
            url, 
            headers={
                "Authorization": f"Bearer {login.json().get('access')}"
            },
            data={
                "read": True
            },
            format='json'
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json().get("read"), True)


class ProfileAndPermissionsTest(APITestCase):
    def setUp(self):
        cache.clear()
        self.user = CustomUser.objects.create_user(username='Test', password='M1234578@!')
        self.other_user = CustomUser.objects.create_user(username='Test-2', password='M1234578@!')
        login = self.client.post(reverse('accounts:token_obtain_pair'), {
            'username': 'Test', 'password': 'M1234578@!'
        })
        self.headers = {'Authorization': f'Bearer {login.json().get("access")}' }

    def test_user_can_read_and_update_own_profile(self):
        url = reverse('accounts:user_details')

        get_response = self.client.get(url, headers=self.headers)
        patch_response = self.client.patch(
            url, {'first_name': 'Nome', 'bio': 'Minha biografia'},
            headers=self.headers, format='json'
        )

        self.user.refresh_from_db()
        self.assertEqual(get_response.status_code, status.HTTP_200_OK)
        self.assertEqual(get_response.json()['username'], 'Test')
        self.assertEqual(patch_response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.user.first_name, 'Nome')
        self.assertEqual(self.user.bio, 'Minha biografia')
        self.assertEqual(self.other_user.first_name, '')

    def test_change_password_requires_old_password(self):
        url = reverse('accounts:change_password')

        wrong_response = self.client.post(
            url, {'old_password': 'errada', 'new_password': 'SenhaNova123@!'},
            headers=self.headers, format='json'
        )
        valid_response = self.client.post(
            url, {'old_password': 'M1234578@!', 'new_password': 'SenhaNova123@!'},
            headers=self.headers, format='json'
        )

        self.user.refresh_from_db()
        self.assertEqual(wrong_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(valid_response.status_code, status.HTTP_200_OK)
        self.assertTrue(self.user.check_password('SenhaNova123@!'))

    def test_cannot_update_other_users_notification(self):
        notification = Notifications.objects.create(description='Outra conta', user=self.other_user)
        url = reverse('accounts:notifications_update', kwargs={'pk': notification.pk})

        response = self.client.patch(url, {'read': True}, headers=self.headers, format='json')

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(Notifications.objects.get(pk=notification.pk).read)


class FollowTest(APITestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(username='ana', password='Senha123@!')
        self.target = CustomUser.objects.create_user(username='bruno', password='Senha123@!', email='privado@example.com')
        self.other = CustomUser.objects.create_user(username='carla', password='Senha123@!')
        self.client.force_authenticate(user=self.user)

    def test_follow_and_unfollow_are_idempotent(self):
        url = reverse('accounts:user_follow', kwargs={'username': 'bruno'})

        with self.captureOnCommitCallbacks(execute=True):
            created = self.client.post(url)
        repeated = self.client.post(url)
        profile = self.client.get(reverse('accounts:public_user', kwargs={'username': 'bruno'}))
        own_profile = self.client.get(reverse('accounts:user_details'))
        removed = self.client.delete(url)
        removed_again = self.client.delete(url)

        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        self.assertEqual(repeated.status_code, status.HTTP_200_OK)
        self.assertEqual(Follow.objects.count(), 0)
        self.assertEqual(profile.data['followers_count'], 1)
        self.assertTrue(profile.data['is_following'])
        self.assertEqual(own_profile.data['following_count'], 1)
        self.assertNotIn('email', profile.data)
        self.assertEqual(Notifications.objects.filter(user=self.target).count(), 1)
        self.assertEqual(removed.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(removed_again.status_code, status.HTTP_204_NO_CONTENT)

    def test_cannot_follow_self_or_missing_user(self):
        self_response = self.client.post(reverse('accounts:user_follow', kwargs={'username': 'ana'}))
        missing_response = self.client.post(reverse('accounts:user_follow', kwargs={'username': 'missing'}))

        self.assertEqual(self_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(missing_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(Follow.objects.exists())
        with self.assertRaises(IntegrityError), transaction.atomic():
            Follow.objects.create(follower=self.user, following=self.user)

    def test_follow_requires_authentication(self):
        self.client.force_authenticate(user=None)
        response = self.client.post(reverse('accounts:user_follow', kwargs={'username': 'bruno'}))

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertFalse(Follow.objects.exists())

    def test_lists_only_requested_users_connections(self):
        Follow.objects.create(follower=self.user, following=self.target)
        Follow.objects.create(follower=self.other, following=self.target)
        Follow.objects.create(follower=self.target, following=self.other)

        followers = self.client.get(reverse('accounts:user_followers', kwargs={'username': 'bruno'}))
        following = self.client.get(reverse('accounts:user_following', kwargs={'username': 'bruno'}))
        missing = self.client.get(reverse('accounts:public_user', kwargs={'username': 'missing'}))

        self.assertEqual([person['username'] for person in followers.data['results']], ['ana', 'carla'])
        self.assertEqual([person['username'] for person in following.data['results']], ['carla'])
        self.assertEqual(followers.data['results'][0]['is_following'], False)
        self.assertEqual(missing.status_code, status.HTTP_404_NOT_FOUND)
