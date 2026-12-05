from ia.models import Conversation
from rest_framework import serializers


class IAChatSerializer(serializers.ModelSerializer):
    class Meta:
        model = Conversation
        fields = "__all__"