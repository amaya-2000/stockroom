"""All database tables. Every table below Company has a company column."""

import secrets
from datetime import timedelta

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models
from django.utils import timezone


class Company(models.Model):
    """A tenant. Every piece of business data belongs to exactly one company."""

    name = models.CharField(max_length=150)
    allow_negative_stock = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Role(models.TextChoices):
    ADMIN = "ADMIN", "Admin"
    MANAGER = "MANAGER", "Manager"
    STAFF = "STAFF", "Staff"


class UserManager(BaseUserManager):
    def create_user(self, email, password, **extra):
        user = self.model(email=email.lower(), **extra)
        user.set_password(password)  # stores a hash, never the plain password
        user.save()
        return user


class User(AbstractBaseUser):
    """Users log in with email. One user belongs to one company."""

    email = models.EmailField(unique=True)
    full_name = models.CharField(max_length=150)
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="users")
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.STAFF)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = UserManager()
    USERNAME_FIELD = "email"

    def __str__(self):
        return self.email


def new_token():
    return secrets.token_urlsafe(32)


def default_expiry():
    return timezone.now() + timedelta(days=3)


class Invite(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE)
    email = models.EmailField()
    role = models.CharField(max_length=10, choices=Role.choices)
    token = models.CharField(max_length=64, unique=True, default=new_token)
    expires_at = models.DateTimeField(default=default_expiry)
    accepted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def is_usable(self):
        return self.accepted_at is None and self.expires_at > timezone.now()


class AuditLog(models.Model):
    """Who did what, and when."""

    company = models.ForeignKey(Company, on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.PROTECT)
    action = models.CharField(max_length=50)
    description = models.CharField(max_length=300)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]


def audit(user, action, description):
    AuditLog.objects.create(
        company=user.company, user=user, action=action, description=description[:300]
    )


# ---------- inventory ----------


class TenantModel(models.Model):
    """Base class: anything inheriting from this belongs to one company."""

    company = models.ForeignKey(Company, on_delete=models.CASCADE)

    class Meta:
        abstract = True


class Category(TenantModel):
    name = models.CharField(max_length=100)

    class Meta:
        ordering = ["name", "id"]
        constraints = [
            models.UniqueConstraint(fields=["company", "name"], name="unique_category_per_company")
        ]


class Warehouse(TenantModel):
    name = models.CharField(max_length=100)
    location = models.CharField(max_length=200, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name", "id"]
        constraints = [
            models.UniqueConstraint(fields=["company", "name"], name="unique_warehouse_per_company")
        ]


class Supplier(TenantModel):
    name = models.CharField(max_length=150)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)

    class Meta:
        ordering = ["name", "id"]


class Product(TenantModel):
    sku = models.CharField(max_length=50)
    name = models.CharField(max_length=150)
    category = models.ForeignKey(Category, null=True, blank=True, on_delete=models.PROTECT)
    unit = models.CharField(max_length=20, default="pcs")
    cost_price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    selling_price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    reorder_level = models.DecimalField(max_digits=12, decimal_places=3, default=0)
    barcode = models.CharField(max_length=64, blank=True)
    is_active = models.BooleanField(default=True)
    # Weighted average cost. Updated only by the stock service.
    average_cost = models.DecimalField(max_digits=14, decimal_places=4, default=0)

    class Meta:
        ordering = ["name", "id"]
        constraints = [
            models.UniqueConstraint(fields=["company", "sku"], name="unique_sku_per_company")
        ]


class StockLevel(TenantModel):
    """Current quantity of a product in a warehouse (a fast summary of the ledger)."""

    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="stock_levels")
    warehouse = models.ForeignKey(Warehouse, on_delete=models.PROTECT)
    quantity = models.DecimalField(max_digits=14, decimal_places=3, default=0)

    class Meta:
        ordering = ["product__name", "id"]
        constraints = [
            models.UniqueConstraint(fields=["product", "warehouse"], name="unique_stock_level")
        ]


class StockMovement(TenantModel):
    """The ledger. Rows are only ever added; a mistake is fixed with a new ADJUSTMENT."""

    class Type(models.TextChoices):
        PURCHASE_IN = "PURCHASE_IN", "Purchase in"
        SALE_OUT = "SALE_OUT", "Sale out"
        TRANSFER = "TRANSFER", "Transfer"
        ADJUSTMENT = "ADJUSTMENT", "Adjustment"
        RETURN = "RETURN", "Return"

    movement_type = models.CharField(max_length=12, choices=Type.choices)
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    from_warehouse = models.ForeignKey(
        Warehouse, null=True, blank=True, on_delete=models.PROTECT, related_name="outgoing"
    )
    to_warehouse = models.ForeignKey(
        Warehouse, null=True, blank=True, on_delete=models.PROTECT, related_name="incoming"
    )
    supplier = models.ForeignKey(Supplier, null=True, blank=True, on_delete=models.PROTECT)
    quantity = models.DecimalField(max_digits=12, decimal_places=3)
    unit_cost = models.DecimalField(max_digits=14, decimal_places=4)
    reference = models.CharField(max_length=60, blank=True)
    note = models.CharField(max_length=300, blank=True)
    created_by = models.ForeignKey(User, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["company", "created_at"])]
        constraints = [
            models.CheckConstraint(condition=models.Q(quantity__gt=0), name="quantity_positive")
        ]

    def save(self, *args, **kwargs):
        if self.pk:
            raise TypeError("Stock movements cannot be edited.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise TypeError("Stock movements cannot be deleted.")
