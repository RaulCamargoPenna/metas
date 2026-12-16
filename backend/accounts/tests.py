from django.urls import reverse
from django.core.cache import cache
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import CustomUser, Notifications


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
