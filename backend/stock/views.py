"""One view for each URL. Every database query filters by request.user.company."""

import logging
from decimal import Decimal

import django_filters
from django.conf import settings
from django.db.models import DecimalField, F, ProtectedError, Q, Sum, Value
from django.db.models.functions import Coalesce
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import generics, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .models import (
    AuditLog,
    Category,
    Invite,
    Product,
    StockLevel,
    StockMovement,
    Supplier,
    User,
    Warehouse,
    audit,
)
from .permissions import IsAdmin, IsManager, ReadOnlyForStaff
from .serializers import (
    AcceptInviteSerializer,
    AuditLogSerializer,
    CategorySerializer,
    CompanySerializer,
    InviteSerializer,
    LowStockSerializer,
    MovementSerializer,
    ProductSerializer,
    SignupSerializer,
    StockLevelSerializer,
    SupplierSerializer,
    UserSerializer,
    ValuationSerializer,
    WarehouseSerializer,
)

logger = logging.getLogger(__name__)


# =============================== login and signup ===============================
# throttle_classes + throttle_scope = rate limit (stops password guessing)


class SignupView(generics.CreateAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"
    serializer_class = SignupSerializer

    def create(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        refresh = RefreshToken.for_user(user)
        tokens = {"access": str(refresh.access_token), "refresh": str(refresh)}
        return Response(tokens, status=201)


class AcceptInviteView(SignupView):
    serializer_class = AcceptInviteSerializer


class LoginSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        attrs["email"] = attrs["email"].lower()
        return super().validate(attrs)


class LoginView(TokenObtainPairView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"
    serializer_class = LoginSerializer


class RefreshView(TokenRefreshView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=UserSerializer)
    def get(self, request):
        return Response(UserSerializer(request.user).data)


# =============================== admin only ===============================


class CompanyView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsAdmin]
    serializer_class = CompanySerializer

    def get_object(self):
        return self.request.user.company  # no id in the URL: you only get your own

    def perform_update(self, serializer):
        company = serializer.save()
        allowed = company.allow_negative_stock
        audit(self.request.user, "company.settings", f"Allow negative stock: {allowed}")


class UserViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdmin]
    serializer_class = UserSerializer
    http_method_names = ["get", "patch"]
    search_fields = ["email", "full_name"]
    queryset = User.objects.none()

    def get_queryset(self):
        return User.objects.filter(company=self.request.user.company).order_by("full_name", "id")

    def perform_update(self, serializer):
        if serializer.instance == self.request.user:
            raise ValidationError("You cannot change your own role or status.")
        user = serializer.save()
        details = f"{user.email}: role={user.role}, active={user.is_active}"
        audit(self.request.user, "user.updated", details)


class InviteView(generics.ListCreateAPIView):
    permission_classes = [IsAdmin]
    serializer_class = InviteSerializer
    queryset = Invite.objects.none()
    filter_backends = []

    def get_queryset(self):
        return Invite.objects.filter(company=self.request.user.company).order_by("-id")

    def create(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        invite = serializer.save(company=request.user.company)
        link = f"{settings.FRONTEND_URL}/accept-invite?token={invite.token}"
        logger.info("Invite link for %s: %s", invite.email, link)  # instead of an email
        audit(request.user, "user.invited", f"Invited {invite.email} as {invite.role}")
        return Response({**serializer.data, "invite_link": link}, status=201)


class AuditLogView(generics.ListAPIView):
    permission_classes = [IsAdmin]
    serializer_class = AuditLogSerializer
    queryset = AuditLog.objects.none()
    filter_backends = []

    def get_queryset(self):
        return AuditLog.objects.filter(company=self.request.user.company)


# =============================== inventory ===============================


def products_with_stock(company):
    """Products of a company, each with total_stock (all warehouses added up)."""
    zero = Value(Decimal(0), output_field=DecimalField())
    return (
        Product.objects.filter(company=company)
        .annotate(total_stock=Coalesce(Sum("stock_levels__quantity"), zero))
        .order_by("name", "id")
    )


class TenantViewSet(viewsets.ModelViewSet):
    """THE tenant isolation rule. The classes below inherit it."""

    permission_classes = [ReadOnlyForStaff]

    def get_queryset(self):
        # You can only see your company's rows. Other ids give "404 not found".
        return super().get_queryset().filter(company=self.request.user.company)

    def perform_create(self, serializer):
        # New rows always get YOUR company, whatever the client sends
        serializer.save(company=self.request.user.company)


class CategoryViewSet(TenantViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    search_fields = ["name"]


class SupplierViewSet(TenantViewSet):
    queryset = Supplier.objects.all()
    serializer_class = SupplierSerializer
    search_fields = ["name", "email"]


class WarehouseViewSet(TenantViewSet):
    queryset = Warehouse.objects.all()
    serializer_class = WarehouseSerializer
    search_fields = ["name", "location"]
    filterset_fields = ["is_active"]
    ordering_fields = ["name"]

    def perform_destroy(self, warehouse):
        if warehouse.stocklevel_set.exists():
            raise ProtectedError("Warehouse has history.", set())
        warehouse.delete()

    @action(detail=True)
    def stock(self, request, pk=None):
        """GET /warehouses/5/stock/"""
        warehouse = self.get_object()  # 404 for another company's warehouse
        levels = StockLevel.objects.filter(warehouse=warehouse)
        page = self.paginate_queryset(levels)
        return self.get_paginated_response(StockLevelSerializer(page, many=True).data)


class ProductViewSet(TenantViewSet):
    queryset = Product.objects.none()
    serializer_class = ProductSerializer
    search_fields = ["sku", "name", "barcode"]
    filterset_fields = ["category", "is_active"]
    ordering_fields = ["name", "sku", "total_stock"]

    def get_queryset(self):
        return products_with_stock(self.request.user.company)


class MovementFilter(django_filters.FilterSet):
    date_from = django_filters.DateFilter(field_name="created_at", lookup_expr="date__gte")
    date_to = django_filters.DateFilter(field_name="created_at", lookup_expr="date__lte")
    warehouse = django_filters.NumberFilter(method="by_warehouse")

    class Meta:
        model = StockMovement
        fields = ["movement_type", "product"]

    def by_warehouse(self, queryset, name, value):
        return queryset.filter(Q(from_warehouse=value) | Q(to_warehouse=value))


class MovementViewSet(viewsets.ModelViewSet):
    """Only GET and POST: history can never be edited or deleted."""

    permission_classes = [IsAuthenticated]
    serializer_class = MovementSerializer
    http_method_names = ["get", "post"]
    queryset = StockMovement.objects.none()
    filterset_class = MovementFilter
    search_fields = ["reference", "product__name", "product__sku"]
    ordering_fields = ["created_at", "quantity"]

    def get_queryset(self):
        movements = StockMovement.objects.filter(company=self.request.user.company)
        # select_related loads the linked names in the same query (faster)
        names = ["product", "from_warehouse", "to_warehouse", "created_by"]
        movements = movements.select_related(*names)
        if self.request.user.role == "STAFF":
            movements = movements.filter(created_by=self.request.user)  # only their own
        return movements

    def create(self, request):
        movement_type = request.data.get("movement_type")
        if request.user.role == "STAFF" and movement_type not in ["PURCHASE_IN", "SALE_OUT"]:
            raise PermissionDenied("Staff can only record stock in and stock out.")
        return super().create(request)


# =============================== reports ===============================


def stock_value(company):
    """Add up quantity x average cost for every stock level."""
    total = StockLevel.objects.filter(company=company).aggregate(
        total=Sum(F("quantity") * F("product__average_cost"))
    )["total"]
    return round(total or Decimal(0), 2)


def low_stock_products(company):
    products = products_with_stock(company).filter(is_active=True)
    return products.filter(total_stock__lte=F("reorder_level"))


class DashboardView(APIView):
    permission_classes = [IsManager]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        company = request.user.company
        recent = StockMovement.objects.filter(company=company)[:5]
        return Response(
            {
                "total_skus": Product.objects.filter(company=company).count(),
                "total_stock_value": stock_value(company),
                "low_stock_count": low_stock_products(company).count(),
                "recent_movements": MovementSerializer(recent, many=True).data,
            }
        )


class StockSummaryView(APIView):
    permission_classes = [IsManager]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        rows = []
        for warehouse in Warehouse.objects.filter(company=request.user.company):
            levels = StockLevel.objects.filter(warehouse=warehouse).select_related("product")
            rows.append(
                {
                    "id": warehouse.id,
                    "name": warehouse.name,
                    "products": sum(1 for level in levels if level.quantity > 0),
                    "quantity": sum(level.quantity for level in levels),
                    "value": round(
                        sum(level.quantity * level.product.average_cost for level in levels), 2
                    ),
                }
            )
        return Response(rows)


class LowStockView(generics.ListAPIView):
    permission_classes = [IsManager]
    serializer_class = LowStockSerializer
    queryset = Product.objects.none()
    filter_backends = []

    def get_queryset(self):
        return low_stock_products(self.request.user.company)


class ValuationView(generics.ListAPIView):
    permission_classes = [IsManager]
    serializer_class = ValuationSerializer
    queryset = Product.objects.none()
    filter_backends = []

    def get_queryset(self):
        return products_with_stock(self.request.user.company)

    def list(self, request):
        response = super().list(request)
        response.data["total_value"] = stock_value(request.user.company)
        return response


class MovementReportView(generics.ListAPIView):
    """?date_from=2026-01-01&date_to=2026-01-31&movement_type=SALE_OUT"""

    permission_classes = [IsManager]
    serializer_class = MovementSerializer
    queryset = StockMovement.objects.none()
    filterset_class = MovementFilter

    def get_queryset(self):
        return StockMovement.objects.filter(company=self.request.user.company)
