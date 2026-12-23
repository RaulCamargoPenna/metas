from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from .views import (
    ActivateAccountView,
    CustomChangePasswordView,
    LoginView,
    NotificationsListView,
    NotificationsUpdateView,
    PasswordResetConfirmView,
    PasswordResetRequestView,
    ResendActivationView,
    PublicUserView,
    UserRegisterView,
    UserConnectionsView,
    UserFollowView,
    UserRetrieveUptade,
)

app_name = 'accounts'

urlpatterns = [
    path("register", UserRegisterView.as_view(), name='register'),
    path('activate', ActivateAccountView.as_view(), name='activate'),
    path('activate/resend', ResendActivationView.as_view(), name='activate_resend'),
    path('password/reset', PasswordResetRequestView.as_view(), name='password_reset'),
    path('password/reset/confirm', PasswordResetConfirmView.as_view(), name='password_reset_confirm'),
    path('token', LoginView.as_view(), name='token_obtain_pair'),
    path('token/refresh', TokenRefreshView.as_view(), name='token_refresh'),
    path('user', UserRetrieveUptade.as_view(), name='user_details'),
    path('change/password', CustomChangePasswordView.as_view(), name='change_password'),
    path('notifications', NotificationsListView.as_view(), name='notifications'),
    path('notifications/<str:pk>', NotificationsUpdateView.as_view(), name='notifications_update'),
    path('users/<str:username>/follow', UserFollowView.as_view(), name='user_follow'),
    path('users/<str:username>/followers', UserConnectionsView.as_view(), {'relation': 'followers'}, name='user_followers'),
    path('users/<str:username>/following', UserConnectionsView.as_view(), {'relation': 'following'}, name='user_following'),
    path('users/<str:username>', PublicUserView.as_view(), name='public_user'),
]
