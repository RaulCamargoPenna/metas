from binascii import Error as Base64Error
import logging
from smtplib import SMTPException

from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.tokens import default_token_generator
from django.db import transaction
from django.db.models import Count, Exists, OuterRef
from django.shortcuts import get_object_or_404
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode
from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework.throttling import ScopedRateThrottle

from .filters import NotificationsFilter
from .models import CustomUser, Follow, Notifications
from .services.auth_emails import activation_token_generator, send_activation_email, send_password_reset_email
from .services.register_notification import notify
from .serializers import (
    ChangePasswordSerializer,
    CustomUserSerializer,
    EmailOrUsernameTokenObtainPairSerializer,
    NotificationsSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    PublicUserSerializer,
    RegisterUserSerializer,
)


logger = logging.getLogger(__name__)


def social_users(request):
    return CustomUser.objects.annotate(
        followers_count=Count('follower_links', distinct=True),
        following_count=Count('following_links', distinct=True),
        is_following=Exists(Follow.objects.filter(follower=request.user, following=OuterRef('pk'))),
    )

class LoginView(TokenObtainPairView):
    serializer_class = EmailOrUsernameTokenObtainPairSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'login'

class UserRegisterView(generics.CreateAPIView):
    queryset = CustomUser.objects.all()
    serializer_class = RegisterUserSerializer
    permission_classes = (AllowAny, )
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'auth_email'

    def perform_create(self, serializer):
        with transaction.atomic():
            user = serializer.save()
            send_activation_email(user)


def user_from_uid(uid):
    try:
        return CustomUser.objects.get(pk=force_str(urlsafe_base64_decode(uid)))
    except (CustomUser.DoesNotExist, ValueError, TypeError, OverflowError, UnicodeDecodeError, Base64Error):
        return None


def valid_link_data(uid, token):
    return isinstance(uid, str) and isinstance(token, str) and bool(uid and token)


class ActivateAccountView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'auth_email'

    def post(self, request):
        uid = request.data.get('uid', '')
        token = request.data.get('token', '')
        user = user_from_uid(uid) if valid_link_data(uid, token) else None
        if not user or user.is_active or not activation_token_generator.check_token(user, token):
            return Response({'detail': 'Link de ativação inválido ou expirado.'}, status=status.HTTP_400_BAD_REQUEST)
        user.is_active = True
        user.save(update_fields=['is_active'])
        return Response({'detail': 'Conta ativada com sucesso.'})


class PasswordResetRequestView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'auth_email'

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = CustomUser.objects.filter(email__iexact=serializer.validated_data['email'], is_active=True).first()
        if user and user.has_usable_password():
            try:
                send_password_reset_email(user)
            except (OSError, SMTPException):
                logger.exception('Could not send password reset email')
        return Response({'detail': 'Se houver uma conta ativa com esse e-mail, enviaremos um link de recuperação.'})


class ResendActivationView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'auth_email'

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = CustomUser.objects.filter(email__iexact=serializer.validated_data['email'], is_active=False).first()
        if user:
            try:
                send_activation_email(user)
            except (OSError, SMTPException):
                logger.exception('Could not resend activation email')
        return Response({'detail': 'Se houver uma conta pendente com esse e-mail, enviaremos um novo link de ativação.'})


class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'auth_email'

    def post(self, request):
        uid = request.data.get('uid', '')
        token = request.data.get('token', '')
        user = user_from_uid(uid) if valid_link_data(uid, token) else None
        if not user or not user.is_active or not default_token_generator.check_token(user, token):
            return Response({'detail': 'Link de recuperação inválido ou expirado.'}, status=status.HTTP_400_BAD_REQUEST)
        serializer = PasswordResetConfirmSerializer(data=request.data, context={'user': user})
        serializer.is_valid(raise_exception=True)
        user.set_password(serializer.validated_data['new_password'])
        user.save(update_fields=['password'])
        return Response({'detail': 'Senha redefinida com sucesso.'})
    
class UserRetrieveUptade(generics.RetrieveUpdateAPIView):
    serializer_class = CustomUserSerializer
    
    def get_object(self):
        return get_object_or_404(social_users(self.request), pk=self.request.user.pk)


class PublicUserView(generics.RetrieveAPIView):
    serializer_class = PublicUserSerializer
    lookup_field = 'username'

    def get_queryset(self):
        return social_users(self.request)


class UserFollowView(APIView):
    def post(self, request, username):
        target = get_object_or_404(CustomUser, username=username)
        if target.pk == request.user.pk:
            return Response({'detail': 'Você não pode seguir a si mesmo.'}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            _, created = Follow.objects.get_or_create(follower=request.user, following=target)
            if created:
                transaction.on_commit(lambda: notify(target, f'{request.user.username} começou a seguir você.'))
        return Response({'following': True}, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

    def delete(self, request, username):
        target = get_object_or_404(CustomUser, username=username)
        Follow.objects.filter(follower=request.user, following=target).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class UserConnectionsView(generics.ListAPIView):
    serializer_class = PublicUserSerializer

    def get_queryset(self):
        target = get_object_or_404(CustomUser, username=self.kwargs['username'])
        relation = self.kwargs['relation']
        users = social_users(self.request)
        if relation == 'followers':
            return users.filter(following_links__following=target).order_by('username')
        return users.filter(follower_links__follower=target).order_by('username')
    
    
class CustomChangePasswordView(APIView):
    serializer_class = ChangePasswordSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.serializer_class(data=request.data, context={'request': request})
        if serializer.is_valid():
            user = request.user
            if user.check_password(serializer.validated_data['old_password']):
                user.set_password(serializer.validated_data['new_password'])
                user.save()
                update_session_auth_hash(request, user)
                return Response({'detail': 'Senha atualizada com sucesso.'}, status=status.HTTP_200_OK)
            
            return Response({'detail': 'Senha antiga incorreta.'}, status=status.HTTP_403_FORBIDDEN)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
class NotificationsListView(generics.ListAPIView):
    serializer_class = NotificationsSerializer
    filterset_class = NotificationsFilter
    
    def get_queryset(self):
        return Notifications.objects.filter(user=self.request.user.pk).order_by("-created_at")

class NotificationsUpdateView(generics.UpdateAPIView):
    serializer_class = NotificationsSerializer
    
    def get_queryset(self):
        return Notifications.objects.filter(user=self.request.user.pk)
