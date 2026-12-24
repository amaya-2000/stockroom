"""Serializers check incoming JSON and turn database rows into JSON."""

from decimal import Decimal

from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from .models import (
    AuditLog,
    Category,
    Company,
    Invite,
    Product,
    StockLevel,
    StockMovement,
    Supplier,
    User,
    Warehouse,
    audit,
)
from .stock_logic import record_movement

# ---------- users and company ----------


class UserSerializer(serializers.ModelSerializer):
    company_name = serializers.CharField(source="company.name", read_only=True)

    class Meta:
        model = User
        fields = ["id", "email", "full_name", "role", "is_active", "company_name"]
        read_only_fields = ["email", "full_name"]  # admin may change only role and is_active


class SignupSerializer(serializers.Serializer):
    company_name = serializers.CharField(max_length=150)
    full_name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, validators=[validate_password])

    def validate_email(self, value):
        value = value.lower()
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("This email is already registered.")
        return value

    @transaction.atomic  # company and admin are created together, or not at all
    def create(self, data):
        company = Company.objects.create(name=data["company_name"])
        user = User.objects.create_user(
            email=data["email"],
            password=data["password"],
            full_name=data["full_name"],
            company=company,
            role="ADMIN",
        )
        audit(user, "company.signup", f"Created company {company.name}")
        return user


class InviteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Invite
        fields = ["id", "email", "role", "expires_at", "accepted_at"]
        read_only_fields = ["expires_at", "accepted_at"]

    def validate_email(self, value):
        value = value.lower()
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value


class AcceptInviteSerializer(serializers.Serializer):
    token = serializers.CharField()
    full_name = serializers.CharField(max_length=150)
    password = serializers.CharField(write_only=True, validators=[validate_password])

    @transaction.atomic
    def create(self, data):
        # select_for_update: two requests cannot use the same invite at once
        invite = Invite.objects.select_for_update().filter(token=data["token"]).first()
        if not invite or not invite.is_usable():
            raise serializers.ValidationError({"token": "Invite is invalid or expired."})
        if User.objects.filter(email=invite.email).exists():
            raise serializers.ValidationError({"token": "This email is already registered."})
        user = User.objects.create_user(
            email=invite.email,
            password=data["password"],
            full_name=data["full_name"],
            company=invite.company,  # company comes from the invite, never from the client
            role=invite.role,
        )
        invite.accepted_at = timezone.now()
        invite.save(update_fields=["accepted_at"])
        audit(user, "user.joined", f"{user.email} joined as {user.role}")
        return user


class CompanySerializer(serializers.ModelSerializer):
    class Meta:
        model = Company
        fields = ["id", "name", "allow_negative_stock"]


class AuditLogSerializer(serializers.ModelSerializer):
    user_email = serializers.CharField(source="user.email", read_only=True)

    class Meta:
        model = AuditLog
        fields = ["id", "user_email", "action", "description", "created_at"]


# ---------- inventory ----------


class TenantRelatedField(serializers.PrimaryKeyRelatedField):
    """A dropdown-style field that only accepts ids from the user's own company."""

    def get_queryset(self):
        request = self.context.get("request")
        queryset = super().get_queryset()
        if not request or not request.user.is_authenticated:
            return queryset.none()
        return queryset.filter(company=request.user.company)


def check_unique(serializer, model, field, value):
    """Is this value already used inside the user's company?"""
    company = serializer.context["request"].user.company
    others = model.objects.filter(company=company, **{field + "__iexact": value})
    if serializer.instance:  # when editing, ignore the row itself
        others = others.exclude(id=serializer.instance.id)
    if others.exists():
        raise serializers.ValidationError("Already exists.")
    return value


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name"]

    def validate_name(self, value):
        return check_unique(self, Category, "name", value)


class WarehouseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Warehouse
        fields = ["id", "name", "location", "is_active"]

    def validate_name(self, value):
        return check_unique(self, Warehouse, "name", value)


class SupplierSerializer(serializers.ModelSerializer):
    class Meta:
        model = Supplier
        fields = ["id", "name", "email", "phone"]


class ProductSerializer(serializers.ModelSerializer):
    category = TenantRelatedField(
        queryset=Category.objects.all(), allow_null=True, required=False
    )
    category_name = serializers.CharField(source="category.name", read_only=True, default=None)
    total_stock = serializers.DecimalField(
        max_digits=14, decimal_places=3, read_only=True, default=Decimal(0)
    )

    class Meta:
        model = Product
        fields = [
            "id", "sku", "name", "category", "category_name", "unit", "cost_price",
            "selling_price", "reorder_level", "barcode", "is_active", "average_cost",
            "total_stock",
        ]
        read_only_fields = ["average_cost"]
        extra_kwargs = {
            field: {"min_value": Decimal(0)}
            for field in ["cost_price", "selling_price", "reorder_level"]
        }

    def validate_sku(self, value):
        return check_unique(self, Product, "sku", value.upper())


class StockLevelSerializer(serializers.ModelSerializer):
    sku = serializers.CharField(source="product.sku")
    product_name = serializers.CharField(source="product.name")
    unit = serializers.CharField(source="product.unit")

    class Meta:
        model = StockLevel
        fields = ["id", "product", "sku", "product_name", "unit", "quantity"]


class MovementSerializer(serializers.ModelSerializer):
    product = TenantRelatedField(queryset=Product.objects.all())
    from_warehouse = TenantRelatedField(
        queryset=Warehouse.objects.filter(is_active=True), allow_null=True, required=False
    )
    to_warehouse = TenantRelatedField(
        queryset=Warehouse.objects.filter(is_active=True), allow_null=True, required=False
    )
    supplier = TenantRelatedField(
        queryset=Supplier.objects.all(), allow_null=True, required=False
    )
    quantity = serializers.DecimalField(
        max_digits=12, decimal_places=3, min_value=Decimal("0.001")
    )
    unit_cost = serializers.DecimalField(
        max_digits=14, decimal_places=4, min_value=Decimal(0), required=False, allow_null=True
    )
    product_name = serializers.CharField(source="product.name", read_only=True)
    from_name = serializers.CharField(source="from_warehouse.name", read_only=True, default=None)
    to_name = serializers.CharField(source="to_warehouse.name", read_only=True, default=None)
    created_by_name = serializers.CharField(source="created_by.full_name", read_only=True)

    class Meta:
        model = StockMovement
        fields = [
            "id", "movement_type", "product", "product_name", "from_warehouse", "from_name",
            "to_warehouse", "to_name", "supplier", "quantity", "unit_cost", "reference",
            "note", "created_by_name", "created_at",
        ]

    def create(self, data):
        return record_movement(user=self.context["request"].user, **data)


# ---------- report rows ----------
class LowStockSerializer(serializers.ModelSerializer):
    total_stock = serializers.DecimalField(max_digits=14, decimal_places=3)

    class Meta:
        model = Product
        fields = ["id", "sku", "name", "unit", "reorder_level", "total_stock"]


class ValuationSerializer(serializers.ModelSerializer):
    total_stock = serializers.DecimalField(max_digits=14, decimal_places=3)
    value = serializers.SerializerMethodField()  # calculated by get_value below

    class Meta:
        model = Product
        fields = ["id", "sku", "name", "total_stock", "average_cost", "value"]

    def get_value(self, product) -> str:
        return str(round(product.total_stock * product.average_cost, 2))
