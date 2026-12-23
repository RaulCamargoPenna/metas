from rest_framework import serializers
from django.contrib.auth.password_validation import validate_password
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from accounts.models import CustomUser, Notifications


class EmailOrUsernameTokenObtainPairSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        identifier = attrs[self.username_field].strip()
        attrs[self.username_field] = identifier
        if '@' in identifier and not CustomUser.objects.filter(username=identifier).exists():
            usernames = list(
                CustomUser.objects.filter(email__iexact=identifier)
                .values_list('username', flat=True)[:2]
            )
            if len(usernames) == 1:
                attrs[self.username_field] = usernames[0]
        return super().validate(attrs)


class CustomUserSerializer(serializers.ModelSerializer):
    followers_count = serializers.IntegerField(read_only=True)
    following_count = serializers.IntegerField(read_only=True)

    class Meta:
        fields = ['username', 'first_name', 'last_name', 'email', 'image', 'bio', 'followers_count', 'following_count']
        model = CustomUser
        read_only_fields = ['email']


class PublicUserSerializer(serializers.ModelSerializer):
    followers_count = serializers.IntegerField(read_only=True)
    following_count = serializers.IntegerField(read_only=True)
    is_following = serializers.BooleanField(read_only=True)
    is_self = serializers.SerializerMethodField()

    class Meta:
        model = CustomUser
        fields = ['username', 'first_name', 'last_name', 'image', 'bio', 'followers_count', 'following_count', 'is_following', 'is_self']

    def get_is_self(self, instance):
        return self.context['request'].user.pk == instance.pk
        
class RegisterUserSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(required=True)

    class Meta:
        fields = ['username', 'first_name', 'last_name', 'email', 'password']
        model = CustomUser
        extra_kwargs = {'password': {'write_only': True}}

    def validate_email(self, value):
        value = value.strip().lower()
        if CustomUser.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError('Este e-mail já está em uso.')
        return value
        
    def validate_password(self, value):
        validate_password(value)
        return value
        
    def create(self, validated_data):
        password = validated_data.pop("password")
        user = CustomUser(**validated_data, is_active=False)
        user.set_password(password)
        user.save()
        
        return user
    
class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(required=True)
    new_password = serializers.CharField(required=True)
    
    def validate_new_password(self, value):
        validate_password(value, self.context.get('request').user if self.context.get('request') else None)
        return value


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    new_password = serializers.CharField()

    def validate_new_password(self, value):
        validate_password(value, self.context['user'])
        return value
    
class NotificationsSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notifications
        fields = "__all__"
        read_only_fields = ['created_at', 'user']
