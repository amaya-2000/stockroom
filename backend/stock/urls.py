"""The list of every API address. All start with /api/v1/"""

from django.urls import path
from rest_framework.routers import SimpleRouter

from . import views

# A router creates list, create, detail, update and delete URLs by itself
router = SimpleRouter()
router.register("users", views.UserViewSet)
router.register("categories", views.CategoryViewSet)
router.register("products", views.ProductViewSet)
router.register("warehouses", views.WarehouseViewSet)
router.register("suppliers", views.SupplierViewSet)
router.register("movements", views.MovementViewSet)

urlpatterns = [
    path("auth/signup/", views.SignupView.as_view()),
    path("auth/login/", views.LoginView.as_view()),
    path("auth/refresh/", views.RefreshView.as_view()),
    path("auth/accept-invite/", views.AcceptInviteView.as_view()),
    path("auth/me/", views.MeView.as_view()),
    path("company/", views.CompanyView.as_view()),
    path("invites/", views.InviteView.as_view()),
    path("audit-logs/", views.AuditLogView.as_view()),
    path("reports/dashboard/", views.DashboardView.as_view()),
    path("reports/stock-summary/", views.StockSummaryView.as_view()),
    path("reports/low-stock/", views.LowStockView.as_view()),
    path("reports/valuation/", views.ValuationView.as_view()),
    path("reports/movements/", views.MovementReportView.as_view()),
    *router.urls,
]
