from django.contrib.auth import update_session_auth_hash
from django.db import transaction
from django.db.models import Count, Exists, OuterRef
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework.throttling import ScopedRateThrottle

from .filters import NotificationsFilter
from .models import CustomUser, Follow, Notifications
from .services.register_notification import notify
from .serializers import (
    ChangePasswordSerializer,
    CustomUserSerializer,
    NotificationsSerializer,
    PublicUserSerializer,
    RegisterUserSerializer,
)


def social_users(request):
    return CustomUser.objects.annotate(
        followers_count=Count('follower_links', distinct=True),
        following_count=Count('following_links', distinct=True),
        is_following=Exists(Follow.objects.filter(follower=request.user, following=OuterRef('pk'))),
    )

class LoginView(TokenObtainPairView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'login'

class UserRegisterView(generics.CreateAPIView):
    queryset = CustomUser.objects.all()
    serializer_class = RegisterUserSerializer
    permission_classes = (AllowAny, )
    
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
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            user = request.user
            if user.check_password(serializer.data.get('old_password')):
                user.set_password(serializer.data.get('new_password'))
                user.save()
                update_session_auth_hash(request, user)
                return Response({'detail': 'Senha atualizada com sucesso.'}, status=status.HTTP_200_OK)
            
            return Response({'detail': 'Senha antiga incorreta.'}, status=status.HTTP_403_FORBIDDEN)
        return Response({"detail":serializer.errors}, status=status.HTTP_400_BAD_REQUEST)
    
class NotificationsListView(generics.ListAPIView):
    serializer_class = NotificationsSerializer
    filterset_class = NotificationsFilter
    
    def get_queryset(self):
        return Notifications.objects.filter(user=self.request.user.pk).order_by("-created_at")

class NotificationsUpdateView(generics.UpdateAPIView):
    serializer_class = NotificationsSerializer
    
    def get_queryset(self):
        return Notifications.objects.filter(user=self.request.user.pk)
