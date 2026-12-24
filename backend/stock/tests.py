"""Run with: python manage.py test"""

import threading
from decimal import Decimal
from unittest.mock import patch

from django.core.cache import cache
from django.db import connection
from django.db.models import Sum
from django.test import TransactionTestCase, skipUnlessDBFeature
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient, APITestCase

from .models import Company, Invite, Product, Role, StockLevel, StockMovement, User, Warehouse
from .stock_logic import change_stock, record_movement


def make_company(name):
    company = Company.objects.create(name=name)
    users = {
        role: User.objects.create_user(
            email=f"{role}@{name}.com".lower(), password="TestPass@123",
            full_name=role, company=company, role=role,
        )
        for role in Role.values
    }
    return {
        "company": company,
        "admin": users["ADMIN"],
        "manager": users["MANAGER"],
        "staff": users["STAFF"],
        "w1": Warehouse.objects.create(company=company, name="W1"),
        "w2": Warehouse.objects.create(company=company, name="W2"),
        "product": Product.objects.create(company=company, sku="SKU1", name=f"{name} item"),
    }


class BaseTest(APITestCase):
    """Two separate companies, A and B, for every test."""

    def setUp(self):
        cache.clear()  # reset rate-limit counters
        self.a = make_company("alpha")
        self.b = make_company("beta")

    def login(self, user):
        self.client.force_authenticate(user)

    def move(self, movement_type, quantity, source=None, destination=None, **extra):
        data = {
            "movement_type": movement_type,
            "product": self.a["product"].id,
            "quantity": quantity,
            "from_warehouse": source and source.id,
            "to_warehouse": destination and destination.id,
            **extra,
        }
        return self.client.post("/api/v1/movements/", data, format="json")

    def stock(self, warehouse):
        level = StockLevel.objects.filter(warehouse=warehouse).first()
        return level.quantity if level else Decimal(0)


class TenantIsolationTests(BaseTest):
    def setUp(self):
        super().setUp()
        self.login(self.a["admin"])

    def test_list_shows_only_own_data(self):
        names = [p["name"] for p in self.client.get("/api/v1/products/").data["results"]]
        self.assertEqual(names, ["alpha item"])

    def test_other_company_object_is_404(self):
        product = f"/api/v1/products/{self.b['product'].id}/"
        warehouse = f"/api/v1/warehouses/{self.b['w1'].id}/"
        self.assertEqual(self.client.get(product).status_code, 404)
        self.assertEqual(self.client.patch(product, {"name": "hack"}).status_code, 404)
        self.assertEqual(self.client.delete(product).status_code, 404)
        self.assertEqual(self.client.get(warehouse + "stock/").status_code, 404)
        user = f"/api/v1/users/{self.b['staff'].id}/"
        self.assertEqual(self.client.patch(user, {"role": "ADMIN"}).status_code, 404)

    def test_cannot_use_other_company_ids_in_a_request(self):
        response = self.move("PURCHASE_IN", 5, destination=self.b["w1"], unit_cost=10)
        self.assertEqual(response.status_code, 400)
        response = self.move(
            "PURCHASE_IN", 5, destination=self.a["w1"], unit_cost=10,
            product=self.b["product"].id,
        )
        self.assertEqual(response.status_code, 400)

    def test_company_field_from_client_is_ignored(self):
        response = self.client.post(
            "/api/v1/warehouses/", {"name": "New", "company": self.b["company"].id}
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(self.a["company"].warehouse_set.filter(name="New").count(), 1)

    def test_same_sku_allowed_in_two_companies_but_not_twice_in_one(self):
        response = self.client.post("/api/v1/products/", {"sku": "sku1", "name": "Again"})
        self.assertEqual(response.status_code, 400)  # SKU1 exists in alpha (and also in beta)

    def test_reports_are_scoped(self):
        data = self.client.get("/api/v1/reports/low-stock/").data
        self.assertEqual(data["count"], 1)


class StockTests(BaseTest):
    def setUp(self):
        super().setUp()
        self.login(self.a["admin"])
        self.w1, self.w2 = self.a["w1"], self.a["w2"]
        self.assertEqual(self.move("PURCHASE_IN", 10, destination=self.w1, unit_cost=100)
                         .status_code, 201)

    def test_transfer_moves_stock(self):
        self.assertEqual(self.move("TRANSFER", 4, self.w1, self.w2).status_code, 201)
        self.assertEqual((self.stock(self.w1), self.stock(self.w2)), (6, 4))

    def test_transfer_rolls_back_if_second_step_fails(self):
        def fail_on_add(user, product, warehouse, change):
            if change > 0:
                raise ValidationError("boom")
            change_stock(user, product, warehouse, change)

        with patch("stock.stock_logic.change_stock", side_effect=fail_on_add):
            self.assertEqual(self.move("TRANSFER", 4, self.w1, self.w2).status_code, 400)
        self.assertEqual((self.stock(self.w1), self.stock(self.w2)), (10, 0))
        self.assertEqual(StockMovement.objects.count(), 1)

    def test_negative_stock_rejected(self):
        response = self.move("SALE_OUT", 11, self.w1)
        self.assertEqual(response.status_code, 400)
        self.assertIn("Not enough stock", response.data["error"]["message"])
        self.assertEqual(self.stock(self.w1), 10)
        self.assertEqual(StockMovement.objects.count(), 1)

    def test_negative_stock_allowed_when_company_enables_it(self):
        self.client.patch("/api/v1/company/", {"allow_negative_stock": True})
        self.assertEqual(self.move("SALE_OUT", 11, self.w1).status_code, 201)
        self.assertEqual(self.stock(self.w1), -1)

    def test_weighted_average_cost(self):
        self.move("PURCHASE_IN", 10, destination=self.w1, unit_cost=200)
        self.move("SALE_OUT", 5, self.w1)
        product = self.a["product"]
        product.refresh_from_db()
        self.assertEqual(product.average_cost, Decimal("150"))
        data = self.client.get("/api/v1/reports/valuation/").data
        self.assertEqual(Decimal(data["total_value"]), Decimal("2250"))  # 15 x 150

    def test_stock_level_matches_ledger(self):
        self.move("TRANSFER", 4, self.w1, self.w2)
        self.move("SALE_OUT", 3, self.w1)
        ledger = StockMovement.objects.filter(to_warehouse=self.w1).aggregate(
            t=Sum("quantity"))["t"]
        ledger -= StockMovement.objects.filter(from_warehouse=self.w1).aggregate(
            t=Sum("quantity"))["t"]
        self.assertEqual(StockLevel.objects.get(warehouse=self.w1).quantity, ledger)

    def test_ledger_is_immutable(self):
        movement = StockMovement.objects.first()
        url = f"/api/v1/movements/{movement.id}/"
        self.assertEqual(self.client.patch(url, {"quantity": 1}).status_code, 405)
        self.assertEqual(self.client.delete(url).status_code, 405)
        with self.assertRaises(TypeError):
            movement.save()
        with self.assertRaises(TypeError):
            movement.delete()

    def test_wrong_warehouse_fields_rejected(self):
        self.assertEqual(self.move("TRANSFER", 1, self.w1, self.w1).status_code, 400)
        self.assertEqual(self.move("SALE_OUT", 1, destination=self.w1).status_code, 400)
        self.assertEqual(self.move("ADJUSTMENT", 1).status_code, 400)


@skipUnlessDBFeature("has_select_for_update")  # needs PostgreSQL
class ConcurrencyTests(TransactionTestCase):
    """Two sales at the same moment must not both take the last items."""

    def test_only_one_of_two_parallel_sales_succeeds(self):
        a = make_company("gamma")
        common = {"user": a["admin"], "product": a["product"]}
        record_movement(movement_type="PURCHASE_IN", quantity=Decimal(10), unit_cost=Decimal(1),
                        to_warehouse=a["w1"], **common)
        results = []
        barrier = threading.Barrier(2)

        def sell():
            barrier.wait()
            try:
                record_movement(movement_type="SALE_OUT", quantity=Decimal(8),
                                from_warehouse=a["w1"], **common)
                results.append("ok")
            except ValidationError:
                results.append("rejected")
            finally:
                connection.close()

        threads = [threading.Thread(target=sell) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(sorted(results), ["ok", "rejected"])
        self.assertEqual(StockLevel.objects.get(warehouse=a["w1"]).quantity, 2)


class RoleTests(BaseTest):
    def test_staff_permissions(self):
        self.login(self.a["staff"])
        w1, w2 = self.a["w1"], self.a["w2"]
        self.assertEqual(self.client.get("/api/v1/products/").status_code, 200)
        self.assertEqual(
            self.client.post("/api/v1/products/", {"sku": "X", "name": "X"}).status_code, 403
        )
        self.assertEqual(
            self.move("PURCHASE_IN", 5, destination=w1, unit_cost=1).status_code, 201
        )
        self.assertEqual(self.move("SALE_OUT", 1, w1).status_code, 201)
        self.assertEqual(self.move("TRANSFER", 1, w1, w2).status_code, 403)
        self.assertEqual(self.move("ADJUSTMENT", 1, w1).status_code, 403)
        self.assertEqual(self.client.get("/api/v1/reports/valuation/").status_code, 403)
        self.assertEqual(self.client.get("/api/v1/users/").status_code, 403)

    def test_manager_permissions(self):
        self.login(self.a["manager"])
        self.assertEqual(
            self.client.post("/api/v1/products/", {"sku": "X", "name": "X"}).status_code, 201
        )
        self.assertEqual(self.client.get("/api/v1/reports/valuation/").status_code, 200)
        self.assertEqual(self.client.get("/api/v1/users/").status_code, 403)
        self.assertEqual(
            self.client.post("/api/v1/invites/", {"email": "x@x.com", "role": "ADMIN"})
            .status_code, 403,
        )

    def test_admin_cannot_demote_self(self):
        self.login(self.a["admin"])
        url = f"/api/v1/users/{self.a['admin'].id}/"
        self.assertEqual(self.client.patch(url, {"role": "STAFF"}).status_code, 400)

    def test_anonymous_gets_401(self):
        response = self.client.get("/api/v1/products/")
        self.assertEqual(response.status_code, 401)
        self.assertIn("message", response.data["error"])


class AuthTests(BaseTest):
    def test_signup_creates_company_admin(self):
        response = self.client.post("/api/v1/auth/signup/", {
            "company_name": "New Co", "full_name": "Owner",
            "email": "Owner@New.com", "password": "Str0ng!Pass99",
        })
        self.assertEqual(response.status_code, 201)
        self.assertIn("refresh", response.data)
        self.assertEqual(User.objects.get(email="owner@new.com").role, "ADMIN")

    def test_invite_flow_works_once(self):
        self.login(self.a["admin"])
        response = self.client.post("/api/v1/invites/", {"email": "n@a.com", "role": "STAFF"})
        self.assertEqual(response.status_code, 201)
        self.client = APIClient()  # a fresh, logged-out client
        data = {"token": Invite.objects.get().token, "full_name": "N",
                "password": "Str0ng!Pass99"}
        self.assertEqual(self.client.post("/api/v1/auth/accept-invite/", data).status_code, 201)
        self.assertEqual(self.client.post("/api/v1/auth/accept-invite/", data).status_code, 400)
        self.assertEqual(User.objects.get(email="n@a.com").company, self.a["company"])

    def test_deactivated_user_cannot_refresh(self):
        creds = {"email": "staff@alpha.com", "password": "TestPass@123"}
        tokens = self.client.post("/api/v1/auth/login/", creds).data
        refresh = {"refresh": tokens["refresh"]}
        self.assertEqual(self.client.post("/api/v1/auth/refresh/", refresh).status_code, 200)

        User.objects.filter(email=creds["email"]).update(is_active=False)
        self.assertEqual(self.client.post("/api/v1/auth/refresh/", refresh).status_code, 401)

    def test_login_is_rate_limited(self):
        creds = {"email": "staff@alpha.com", "password": "wrong"}
        codes = [self.client.post("/api/v1/auth/login/", creds).status_code for _ in range(11)]
        self.assertEqual(codes[-1], 429)
