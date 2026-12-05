import uuid

from django.db import models

from accounts.models import CustomUser


class Conversation(models.Model):
    ROLES = [
        ('AI', 'AI'),
        ('HUMAN', 'HUMAN'),
    ]
    id = models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True)
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    role = models.CharField(choices=ROLES)
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)