import secrets

from django.contrib.auth import password_validation
from django.db import transaction
from rest_framework import serializers
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field

from .contact import normalize_email, normalize_phone
from .models import ClientProfile, MaintenanceStaff, OneTimeCode, Role, TrainerProfile, User


def clean_phone(value, exclude_user=None):
    """Blank stays blank; anything else must be a real phone number nobody else has."""
    if not value or not value.strip():
        return ''
    phone = normalize_phone(value)
    if phone is None:
        raise serializers.ValidationError('Enter a valid mobile number, for example 98765 43210.')
    qs = User.objects.filter(phone=phone)
    if exclude_user is not None:
        qs = qs.exclude(pk=exclude_user.pk)
    if qs.exists():
        raise serializers.ValidationError('An account with this phone number already exists.')
    return phone


class ClientProfileSerializer(serializers.ModelSerializer):
    assigned_trainer_name = serializers.CharField(source='assigned_trainer.user.full_name', read_only=True, default=None)

    class Meta:
        model = ClientProfile
        fields = ['id', 'member_code', 'goal', 'experience_level', 'date_of_birth', 'height_cm', 'weight_kg', 'preferences',
                  'share_measurements', 'share_photos', 'restriction_tags', 'assigned_trainer', 'assigned_trainer_name']
        read_only_fields = ['id', 'member_code', 'restriction_tags', 'assigned_trainer']


class TrainerProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = TrainerProfile
        fields = ['id', 'trainer_code', 'specialization', 'bio', 'experience_years', 'certifications']
        read_only_fields = ['id', 'trainer_code']


class MaintenanceStaffSerializer(serializers.ModelSerializer):
    class Meta:
        model = MaintenanceStaff
        fields = ['id', 'employee_id', 'skills']


def profile_data(user):
    try:
        if user.role == Role.CLIENT:
            return ClientProfileSerializer(user.client_profile).data
        if user.role == Role.TRAINER:
            return TrainerProfileSerializer(user.trainer_profile).data
        if user.role == Role.MAINTENANCE:
            return MaintenanceStaffSerializer(user.maintenance_profile).data
    except (ClientProfile.DoesNotExist, TrainerProfile.DoesNotExist, MaintenanceStaff.DoesNotExist):
        return None
    return None


class UserSerializer(serializers.ModelSerializer):
    profile = serializers.SerializerMethodField()
    has_password = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'email', 'full_name', 'phone', 'role', 'is_active', 'must_change_password', 'email_verified', 'has_password', 'date_joined', 'profile']
        read_only_fields = fields

    @extend_schema_field(OpenApiTypes.BOOL)
    def get_has_password(self, obj):
        return obj.has_usable_password()

    @extend_schema_field(OpenApiTypes.OBJECT)
    def get_profile(self, obj):
        return profile_data(obj)


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, style={'input_type': 'password'})
    full_name = serializers.CharField(max_length=150, min_length=2)
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True)
    goal = serializers.ChoiceField(choices=ClientProfile._meta.get_field('goal').choices, required=False)
    experience_level = serializers.ChoiceField(choices=ClientProfile._meta.get_field('experience_level').choices, required=False)

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError('An account with this email already exists.')
        return value

    def validate_phone(self, value):
        return clean_phone(value)

    def validate(self, attrs):
        probe = User(email=attrs['email'], full_name=attrs['full_name'])
        try:
            password_validation.validate_password(attrs['password'], probe)
        except Exception as exc:  # DjangoValidationError
            raise serializers.ValidationError({'password': list(getattr(exc, 'messages', [str(exc)]))})
        return attrs

    @transaction.atomic
    def create(self, validated):
        user = User.objects.create_user(email=validated['email'], password=validated['password'], full_name=validated['full_name'],
                                        phone=validated.get('phone', ''), role=Role.CLIENT)
        ClientProfile.objects.create(user=user, goal=validated.get('goal', 'general_fitness'),
                                     experience_level=validated.get('experience_level', 'beginner'))
        return user


class OtpRegisterDetailsSerializer(serializers.Serializer):
    """Details for a new client. The email is verified with a code; the mobile number is an optional contact detail and is not used to sign in."""
    full_name = serializers.CharField(max_length=150, min_length=2)
    email = serializers.EmailField()
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True)
    goal = serializers.ChoiceField(choices=ClientProfile._meta.get_field('goal').choices, required=False)
    experience_level = serializers.ChoiceField(choices=ClientProfile._meta.get_field('experience_level').choices, required=False)

    def validate_full_name(self, value):
        return ' '.join(value.split())

    def validate_email(self, value):
        email = normalize_email(value)
        if email is None:
            raise serializers.ValidationError('Enter a valid email address.')
        if User.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError('An account with this email already exists. Sign in instead.')
        return email

    def validate_phone(self, value):
        return clean_phone(value)

    @transaction.atomic
    def create(self, validated):
        user = User(email=validated['email'], full_name=validated['full_name'], phone=validated.get('phone', ''), role=Role.CLIENT, email_verified=True)
        user.set_unusable_password()
        user.save()
        ClientProfile.objects.create(user=user, goal=validated.get('goal', 'general_fitness'), experience_level=validated.get('experience_level', 'beginner'))
        return user


class OtpRequestSerializer(serializers.Serializer):
    identifier = serializers.CharField(max_length=254)
    purpose = serializers.ChoiceField(choices=['login'], default='login')


class OtpVerifySerializer(serializers.Serializer):
    identifier = serializers.CharField(max_length=254)
    code = serializers.CharField(max_length=12)
    portal = serializers.ChoiceField(choices=Role.choices, required=False)


class OtpRegisterVerifySerializer(OtpRegisterDetailsSerializer):
    code = serializers.CharField(max_length=12)


class DemoLoginSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=Role.choices)


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)
    portal = serializers.ChoiceField(choices=Role.choices, required=False)


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(required=False, allow_blank=True)   # not needed to set a first password on a code-only account
    new_password = serializers.CharField()

    def validate(self, attrs):
        user = self.context['request'].user
        if user.has_usable_password() and not user.check_password(attrs.get('current_password', '')):
            raise serializers.ValidationError({'current_password': 'The current password is not correct.'})
        try:
            password_validation.validate_password(attrs['new_password'], user)
        except Exception as exc:
            raise serializers.ValidationError({'new_password': list(getattr(exc, 'messages', [str(exc)]))})
        return attrs


class MeUpdateSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150, min_length=2, required=False)
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True)
    profile = serializers.DictField(required=False)

    def validate_phone(self, value):
        return clean_phone(value, exclude_user=self.context.get('user'))

    def update(self, user, validated):
        for f in ('full_name', 'phone'):
            if f in validated:
                setattr(user, f, validated[f])
        user.save()
        data = validated.get('profile')
        if data:
            if user.role == Role.CLIENT:
                s = ClientProfileSerializer(user.client_profile, data=data, partial=True)
            elif user.role == Role.TRAINER:
                s = TrainerProfileSerializer(user.trainer_profile, data=data, partial=True)
            elif user.role == Role.MAINTENANCE:
                s = MaintenanceStaffSerializer(user.maintenance_profile, data={k: v for k, v in data.items() if k != 'employee_id'}, partial=True)
            else:
                return user
            s.is_valid(raise_exception=True)
            was = {f: getattr(user.client_profile, f) for f in ('share_photos', 'share_measurements')} if user.role == Role.CLIENT else {}
            s.save()
            if was:
                self._tell_trainer_about_sharing(user.client_profile, was)
        return user

    @staticmethod
    def _tell_trainer_about_sharing(client, was):
        """Turning sharing ON tells the assigned trainer, so they know they can now look. Turning it off is silent: access simply ends."""
        from apps.notifications.services import notify
        trainer = client.assigned_trainer
        if trainer is None:
            return
        for field, what in (('share_photos', 'progress photos'), ('share_measurements', 'body measurements')):
            if getattr(client, field) and not was[field]:
                notify(trainer.user, f'{client.user.full_name} shared their {what}', f'You can now see their {what} on their client page. They can switch this off at any time.', 'workout', f'/trainer/clients/{client.pk}')


class AdminUserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False, allow_blank=True)
    profile = serializers.DictField(write_only=True, required=False)
    profile_data = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'email', 'full_name', 'phone', 'role', 'is_active', 'must_change_password', 'date_joined',
                  'password', 'profile', 'profile_data']
        read_only_fields = ['id', 'date_joined', 'must_change_password', 'profile_data']

    @extend_schema_field(OpenApiTypes.OBJECT)
    def get_profile_data(self, obj):
        return profile_data(obj)

    def validate_email(self, value):
        value = value.strip().lower()
        qs = User.objects.filter(email__iexact=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError('An account with this email already exists.')
        return value

    def validate_phone(self, value):
        return clean_phone(value, exclude_user=self.instance)

    def validate(self, attrs):
        req = self.context['request']
        if self.instance and self.instance.pk == req.user.pk:
            if 'role' in attrs and attrs['role'] != self.instance.role:
                raise serializers.ValidationError('You cannot change your own role.')
            if attrs.get('is_active') is False:
                raise serializers.ValidationError('You cannot suspend your own account.')
        pw = attrs.get('password')
        if pw:
            try:
                password_validation.validate_password(pw, self.instance or User(email=attrs.get('email', ''), full_name=attrs.get('full_name', '')))
            except Exception as exc:
                raise serializers.ValidationError({'password': list(getattr(exc, 'messages', [str(exc)]))})
        return attrs

    def _ensure_profile(self, user, data):
        data = data or {}
        if user.role == Role.CLIENT:
            ClientProfile.objects.get_or_create(user=user)
        elif user.role == Role.TRAINER:
            tp, _ = TrainerProfile.objects.get_or_create(user=user)
            for k in ('specialization', 'bio', 'certifications', 'experience_years'):
                if k in data:
                    setattr(tp, k, data[k])
            tp.save()
        elif user.role == Role.MAINTENANCE:
            ms = getattr(user, 'maintenance_profile', None)
            if ms is None:
                ms = MaintenanceStaff(user=user, employee_id=data.get('employee_id') or f'MS-{secrets.token_hex(3).upper()}')
            elif data.get('employee_id'):
                ms.employee_id = data['employee_id']
            ms.skills = data.get('skills', ms.skills)
            ms.save()

    @transaction.atomic
    def create(self, validated):
        profile = validated.pop('profile', None)
        password = validated.pop('password', '') or ''
        temp = None
        if not password:
            temp = password = secrets.token_urlsafe(9)
        user = User(**validated)
        user.set_password(password)
        user.must_change_password = bool(temp)
        if user.role == Role.ADMIN:
            user.is_staff = True
        user.save()
        self._ensure_profile(user, profile)
        user._temporary_password = temp
        return user

    @transaction.atomic
    def update(self, instance, validated):
        profile = validated.pop('profile', None)
        password = validated.pop('password', '')
        for k, v in validated.items():
            setattr(instance, k, v)
        if password:
            instance.set_password(password)
            instance.must_change_password = True
        instance.is_staff = instance.role == Role.ADMIN
        instance.save()
        self._ensure_profile(instance, profile)
        return instance

    def to_representation(self, instance):
        data = super().to_representation(instance)
        temp = getattr(instance, '_temporary_password', None)
        if temp:
            data['temporary_password'] = temp
        return data


class ClientDetailSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source='user.full_name', read_only=True)
    email = serializers.EmailField(source='user.email', read_only=True)
    phone = serializers.CharField(source='user.phone', read_only=True)
    is_active = serializers.BooleanField(source='user.is_active', read_only=True)
    user_id = serializers.IntegerField(source='user.id', read_only=True)
    assigned_trainer_name = serializers.CharField(source='assigned_trainer.user.full_name', read_only=True, default=None)
    membership_status = serializers.SerializerMethodField()
    membership_end = serializers.SerializerMethodField()

    class Meta:
        model = ClientProfile
        fields = ['id', 'member_code', 'user_id', 'full_name', 'email', 'phone', 'is_active', 'goal', 'experience_level', 'date_of_birth', 'height_cm',
                  'weight_kg', 'preferences', 'share_measurements', 'share_photos', 'restriction_tags', 'trainer_notes', 'assigned_trainer',
                  'assigned_trainer_name', 'membership_status', 'membership_end']
        read_only_fields = ['id', 'member_code', 'date_of_birth', 'height_cm', 'weight_kg', 'preferences', 'share_measurements', 'share_photos', 'assigned_trainer']

    def _membership(self, obj):
        from apps.memberships.services import current_membership
        return current_membership(obj)

    @extend_schema_field(OpenApiTypes.STR)
    def get_membership_status(self, obj):
        m = self._membership(obj)
        return m.status if m else 'none'

    @extend_schema_field(OpenApiTypes.DATE)
    def get_membership_end(self, obj):
        m = self._membership(obj)
        return m.end_date if m else None

    def validate_restriction_tags(self, value):
        if not isinstance(value, list) or not all(isinstance(t, str) and 0 < len(t) <= 30 for t in value) or len(value) > 20:
            raise serializers.ValidationError('Provide a list of short text tags.')
        return sorted({t.strip().lower().replace(' ', '_') for t in value})

    def validate(self, attrs):
        req = self.context['request']
        if req.user.role == Role.TRAINER:
            allowed = {'restriction_tags', 'trainer_notes'}
            extra = set(attrs) - allowed
            if extra:
                raise serializers.ValidationError('Trainers can only change restrictions and notes.')
        return attrs


class TrainerListSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source='user.full_name', read_only=True)
    email = serializers.EmailField(source='user.email', read_only=True)
    client_count = serializers.SerializerMethodField()

    class Meta:
        model = TrainerProfile
        fields = ['id', 'trainer_code', 'full_name', 'email', 'specialization', 'experience_years', 'certifications', 'client_count']

    @extend_schema_field(OpenApiTypes.INT)
    def get_client_count(self, obj):
        return obj.clients.count()
