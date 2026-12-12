from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from .views import (
    CustomChangePasswordView,
    LoginView,
    NotificationsListView,
    NotificationsUpdateView,
    UserRegisterView,
    UserRetrieveUptade,
)

app_name = 'accounts'

urlpatterns = [
    path("register", UserRegisterView.as_view(), name='register'),
    path('token', LoginView.as_view(), name='token_obtain_pair'),
    path('token/refresh', TokenRefreshView.as_view(), name='token_refresh'),
    path('user', UserRetrieveUptade.as_view(), name='user_details'),
    path('change/password', CustomChangePasswordView.as_view(), name='change_password'),
    path('notifications', NotificationsListView.as_view(), name='notifications'),
    path('notifications/<str:pk>', NotificationsUpdateView.as_view(), name='notifications_update'),
]