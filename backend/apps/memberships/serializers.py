from rest_framework import serializers
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field

from .models import Membership, MembershipPlan, Offer, Payment


class MembershipPlanSerializer(serializers.ModelSerializer):
    active_members = serializers.IntegerField(read_only=True, default=None)

    class Meta:
        model = MembershipPlan
        fields = ['id', 'name', 'description', 'duration_days', 'price', 'features', 'is_active', 'is_featured', 'active_members']

    def validate_features(self, value):
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise serializers.ValidationError('Features must be a list of short text lines.')
        return [v.strip()[:120] for v in value if v.strip()][:12]


class OfferSerializer(serializers.ModelSerializer):
    applicable_plans = serializers.PrimaryKeyRelatedField(many=True, queryset=MembershipPlan.objects.all(), required=False)
    is_current = serializers.BooleanField(read_only=True)
    redemptions = serializers.SerializerMethodField()

    class Meta:
        model = Offer
        fields = ['id', 'code', 'title', 'description', 'discount_type', 'value', 'valid_from', 'valid_to', 'max_redemptions',
                  'per_client_limit', 'applicable_plans', 'is_active', 'is_current', 'redemptions']

    @extend_schema_field(OpenApiTypes.INT)
    def get_redemptions(self, obj):
        return obj.payments.filter(status='paid').count()

    def validate(self, attrs):
        start = attrs.get('valid_from', getattr(self.instance, 'valid_from', None))
        end = attrs.get('valid_to', getattr(self.instance, 'valid_to', None))
        if start and end and end < start:
            raise serializers.ValidationError('The offer cannot end before it starts.')
        kind = attrs.get('discount_type', getattr(self.instance, 'discount_type', 'percent'))
        value = attrs.get('value', getattr(self.instance, 'value', 0))
        if kind == 'percent' and not (0 < value <= 90):
            raise serializers.ValidationError('A percentage discount must be between 1 and 90.')
        code = attrs.get('code')
        if code is not None:
            code = code.strip().upper()
            if not code.replace('-', '').replace('_', '').isalnum():
                raise serializers.ValidationError('Codes can only contain letters, numbers, dashes and underscores.')
            clash = Offer.objects.filter(code=code)
            if self.instance:
                clash = clash.exclude(pk=self.instance.pk)
            if clash.exists():
                raise serializers.ValidationError('That code is already in use.')
            attrs['code'] = code
        return attrs


class ActiveOfferSerializer(serializers.ModelSerializer):
    """What a client may see of an offer. No redemption counts or limits."""
    class Meta:
        model = Offer
        fields = ['id', 'code', 'title', 'description', 'discount_type', 'value', 'valid_to', 'applicable_plans']


class MembershipSerializer(serializers.ModelSerializer):
    plan_name = serializers.CharField(source='plan.name', read_only=True)
    client_name = serializers.CharField(source='client.user.full_name', read_only=True)
    status = serializers.CharField(source='effective_status', read_only=True)
    days_left = serializers.IntegerField(read_only=True)
    receipt_no = serializers.CharField(source='payment.receipt_no', read_only=True, default=None)

    class Meta:
        model = Membership
        fields = ['id', 'client', 'client_name', 'plan', 'plan_name', 'start_date', 'end_date', 'status', 'days_left', 'cancelled_reason', 'receipt_no']


class PaymentSerializer(serializers.ModelSerializer):
    plan_name = serializers.CharField(source='plan.name', read_only=True)
    client_name = serializers.CharField(source='client.user.full_name', read_only=True)
    offer_code = serializers.CharField(source='offer.code', read_only=True, default=None)

    class Meta:
        model = Payment
        fields = ['id', 'receipt_no', 'client', 'client_name', 'plan', 'plan_name', 'offer_code', 'original_amount', 'discount_amount', 'amount',
                  'currency', 'status', 'gateway', 'gateway_order_id', 'gateway_payment_id', 'method_note', 'failure_reason', 'paid_at',
                  'refunded_at', 'created_at', 'membership']


class PaymentDetailSerializer(PaymentSerializer):
    class Meta(PaymentSerializer.Meta):
        fields = PaymentSerializer.Meta.fields + ['events']


class QuoteSerializer(serializers.Serializer):
    plan = serializers.PrimaryKeyRelatedField(queryset=MembershipPlan.objects.all())
    coupon_code = serializers.CharField(required=False, allow_blank=True, max_length=30)


class VerifySerializer(serializers.Serializer):
    order_id = serializers.CharField(max_length=64)
    payment_id = serializers.CharField(max_length=64)
    signature = serializers.CharField(max_length=128)


class FailureSerializer(serializers.Serializer):
    order_id = serializers.CharField(max_length=64)
    reason = serializers.CharField(required=False, allow_blank=True, max_length=200)


class MockCheckoutSerializer(serializers.Serializer):
    order_id = serializers.CharField(max_length=64)
    outcome = serializers.ChoiceField(choices=['success', 'failure'], default='success')


class ManualPaymentSerializer(serializers.Serializer):
    client = serializers.IntegerField()
    plan = serializers.PrimaryKeyRelatedField(queryset=MembershipPlan.objects.all())
    method = serializers.ChoiceField(choices=['cash', 'card', 'upi'], default='cash')


class ReasonSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=200)


class ExtendSerializer(serializers.Serializer):
    days = serializers.IntegerField(min_value=1, max_value=365)
