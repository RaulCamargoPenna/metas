from django.db import IntegrityError, transaction
from django.urls import reverse
from django.core.cache import cache
from django.core import mail
from unittest.mock import patch
from urllib.parse import urlsplit
import re
from datetime import timedelta
from django.utils import timezone
from django.contrib.auth.tokens import default_token_generator
from accounts.services.auth_emails import activation_token_generator
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import CustomUser, Follow, Notifications


class AuthTestCases(APITestCase):
    def setUp(self):
        cache.clear()

        
    def test_create_existent_username(self):
        
        CustomUser.objects.create(username='Test12', password='M1234578@!')
        
        url = reverse('accounts:register')
        data={"username": 'Test12', 'email': 'test12@example.com', 'password': 'M1234578@!'}
        
        response = self.client.post(url, data, format='json')
       
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(CustomUser.objects.count(), 1)
        
    def test_create_user(self):
        
        url = reverse('accounts:register')
        data={"username": 'Test12', 'email': 'test12@example.com', 'password': 'M1234578@!'}
        
        response = self.client.post(url, data, format='json')
       
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(CustomUser.objects.count(), 1)
        self.assertFalse(CustomUser.objects.get(username='Test12').is_active)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('/ativar-conta/', mail.outbox[0].body)
        self.assertNotIn('password', response.data)

    def test_activate_account_from_email_link(self):
        self.client.post(reverse('accounts:register'), {
            'username': 'ana', 'email': 'ana@example.com', 'password': 'Senha123@!'
        })
        url = re.search(r'https?://\S+/ativar-conta/\S+', mail.outbox[0].body).group(0)
        uid, token = urlsplit(url).path.rstrip('/').split('/')[-2:]
        blocked = self.client.post(reverse('accounts:token_obtain_pair'), {'username': 'ana', 'password': 'Senha123@!'})
        activated = self.client.post(reverse('accounts:activate'), {'uid': uid, 'token': token})
        replay = self.client.post(reverse('accounts:activate'), {'uid': uid, 'token': token})
        login = self.client.post(reverse('accounts:token_obtain_pair'), {'username': 'ana', 'password': 'Senha123@!'})

        self.assertEqual(blocked.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(activated.status_code, status.HTTP_200_OK)
        self.assertEqual(replay.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(login.status_code, status.HTTP_200_OK)

    def test_register_rejects_duplicate_email_case_insensitively(self):
        CustomUser.objects.create_user(username='ana', email='ANA@example.com', password='Senha123@!')
        response = self.client.post(reverse('accounts:register'), {
            'username': 'outra', 'email': 'ana@example.com', 'password': 'Senha123@!'
        })
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(CustomUser.objects.count(), 1)

    def test_register_rolls_back_when_email_cannot_be_sent(self):
        with patch('accounts.services.auth_emails.send_mail', side_effect=OSError('SMTP unavailable')):
            with self.assertRaises(OSError):
                self.client.post(reverse('accounts:register'), {
                    'username': 'ana', 'email': 'ana@example.com', 'password': 'Senha123@!'
                })
        self.assertFalse(CustomUser.objects.filter(username='ana').exists())

    def test_password_reset_uses_single_use_link_and_generic_request_response(self):
        user = CustomUser.objects.create_user(username='ana', email='ana@example.com', password='Senha123@!')
        login = self.client.post(reverse('accounts:token_obtain_pair'), {'username': 'ana', 'password': 'Senha123@!'})
        old_access = login.data['access']
        unknown = self.client.post(reverse('accounts:password_reset'), {'email': 'other@example.com'})
        known = self.client.post(reverse('accounts:password_reset'), {'email': 'ANA@example.com'})
        self.assertEqual(unknown.data, known.data)
        self.assertEqual(len(mail.outbox), 1)
        url = re.search(r'https?://\S+/redefinir-senha/\S+', mail.outbox[0].body).group(0)
        uid, token = urlsplit(url).path.rstrip('/').split('/')[-2:]
        invalid = self.client.post(reverse('accounts:password_reset_confirm'), {
            'uid': uid, 'token': 'invalid', 'new_password': 'OutraSenha123@!'
        })
        weak = self.client.post(reverse('accounts:password_reset_confirm'), {
            'uid': uid, 'token': token, 'new_password': '123'
        })
        valid = self.client.post(reverse('accounts:password_reset_confirm'), {
            'uid': uid, 'token': token, 'new_password': 'OutraSenha123@!'
        })
        replay = self.client.post(reverse('accounts:password_reset_confirm'), {
            'uid': uid, 'token': token, 'new_password': 'TerceiraSenha123@!'
        })
        user.refresh_from_db()
        self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(weak.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(valid.status_code, status.HTTP_200_OK)
        self.assertEqual(replay.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(user.check_password('OutraSenha123@!'))
        old_session = self.client.get(reverse('accounts:user_details'), headers={'Authorization': f'Bearer {old_access}'})
        self.assertEqual(old_session.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_inactive_account_cannot_request_password_reset(self):
        CustomUser.objects.create_user(username='ana', email='ana@example.com', password='Senha123@!', is_active=False)
        response = self.client.post(reverse('accounts:password_reset'), {'email': 'ana@example.com'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 0)

    def test_inactive_account_can_request_new_activation_link(self):
        CustomUser.objects.create_user(username='ana', email='ana@example.com', password='Senha123@!', is_active=False)
        unknown = self.client.post(reverse('accounts:activate_resend'), {'email': 'other@example.com'})
        sent = self.client.post(reverse('accounts:activate_resend'), {'email': 'ANA@example.com'})
        self.assertEqual(unknown.data, sent.data)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('/ativar-conta/', mail.outbox[0].body)

    def test_email_delivery_failure_does_not_reveal_existing_account(self):
        CustomUser.objects.create_user(username='ana', email='ana@example.com', password='Senha123@!')
        with patch('accounts.views.send_password_reset_email', side_effect=OSError('SMTP unavailable')):
            with patch('accounts.views.logger.exception'):
                known = self.client.post(reverse('accounts:password_reset'), {'email': 'ana@example.com'})
        unknown = self.client.post(reverse('accounts:password_reset'), {'email': 'other@example.com'})
        self.assertEqual(known.status_code, status.HTTP_200_OK)
        self.assertEqual(known.data, unknown.data)

    def test_links_expire_and_reject_malformed_data(self):
        user = CustomUser.objects.create_user(username='ana', email='ana@example.com', password='Senha123@!', is_active=False)
        from django.utils.encoding import force_bytes
        from django.utils.http import urlsafe_base64_encode
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        activation = activation_token_generator.make_token(user)
        with patch.object(activation_token_generator, '_now', return_value=timezone.now().replace(tzinfo=None) + timedelta(days=2)):
            expired = self.client.post(reverse('accounts:activate'), {'uid': uid, 'token': activation})
        malformed = self.client.post(reverse('accounts:activate'), {'uid': 12, 'token': ['bad']}, format='json')
        self.assertEqual(expired.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(malformed.status_code, status.HTTP_400_BAD_REQUEST)
        user.is_active = True
        user.save(update_fields=['is_active'])
        reset = default_token_generator.make_token(user)
        with patch.object(default_token_generator, '_now', return_value=timezone.now().replace(tzinfo=None) + timedelta(days=2)):
            expired_reset = self.client.post(reverse('accounts:password_reset_confirm'), {
                'uid': uid, 'token': reset, 'new_password': 'NovaSenha123@!'
            })
        self.assertEqual(expired_reset.status_code, status.HTTP_400_BAD_REQUEST)
        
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

    def test_login_accepts_email_case_insensitively(self):
        CustomUser.objects.create_user(username='ana', email='Ana@Example.com', password='Senha123@!')
        response = self.client.post(reverse('accounts:token_obtain_pair'), {
            'username': 'ANA@example.COM', 'password': 'Senha123@!'
        })
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)

    def test_login_with_email_rejects_wrong_password_or_inactive_user(self):
        user = CustomUser.objects.create_user(username='ana', email='ana@example.com', password='Senha123@!')
        wrong_password = self.client.post(reverse('accounts:token_obtain_pair'), {
            'username': 'ana@example.com', 'password': 'errada'
        })
        user.is_active = False
        user.save(update_fields=['is_active'])
        inactive = self.client.post(reverse('accounts:token_obtain_pair'), {
            'username': 'ana@example.com', 'password': 'Senha123@!'
        })
        self.assertEqual(wrong_password.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(inactive.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_email_login_rejects_ambiguous_legacy_addresses(self):
        CustomUser.objects.create_user(username='ana', email='shared@example.com', password='Senha123@!')
        CustomUser.objects.create_user(username='bruna', email='SHARED@example.com', password='OutraSenha123@!')
        response = self.client.post(reverse('accounts:token_obtain_pair'), {
            'username': 'shared@example.com', 'password': 'Senha123@!'
        })
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_exact_username_takes_precedence_when_it_contains_at(self):
        CustomUser.objects.create_user(username='ana@example.com', email='other@example.com', password='Senha123@!')
        CustomUser.objects.create_user(username='bruna', email='ana@example.com', password='OutraSenha123@!')
        response = self.client.post(reverse('accounts:token_obtain_pair'), {
            'username': 'ana@example.com', 'password': 'Senha123@!'
        })
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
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

    def test_email_cannot_be_changed_without_verification(self):
        response = self.client.patch(reverse('accounts:user_details'), {'email': 'new@example.com'}, headers=self.headers)
        self.user.refresh_from_db()
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.user.email, '')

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
