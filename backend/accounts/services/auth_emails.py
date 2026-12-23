from urllib.parse import quote

from django.conf import settings
from django.contrib.auth.tokens import PasswordResetTokenGenerator, default_token_generator
from django.core.mail import send_mail
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode


class ActivationTokenGenerator(PasswordResetTokenGenerator):
    def _make_hash_value(self, user, timestamp):
        return f'{user.pk}{user.password}{timestamp}{user.is_active}{user.email}'


activation_token_generator = ActivationTokenGenerator()


def user_link(path, user, token_generator):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = token_generator.make_token(user)
    return f'{settings.FRONTEND_URL}/{path}/{quote(uid)}/{quote(token)}'


def send_activation_email(user):
    link = user_link('ativar-conta', user, activation_token_generator)
    send_mail(
        'Ative sua conta no Metas',
        f'Olá, {user.username}!\n\nConfirme seu e-mail e ative sua conta neste link:\n{link}\n\nO link expira em 24 horas.',
        None,
        [user.email],
    )


def send_password_reset_email(user):
    link = user_link('redefinir-senha', user, default_token_generator)
    send_mail(
        'Redefina sua senha no Metas',
        f'Olá, {user.username}!\n\nPara criar uma nova senha, acesse:\n{link}\n\nO link expira em 24 horas. Se não foi você, ignore esta mensagem.',
        None,
        [user.email],
    )
