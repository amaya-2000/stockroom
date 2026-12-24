"""python manage.py seed_demo  -> creates a demo company with sample data."""

from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from stock.models import Category, Company, Product, Role, Supplier, User, Warehouse
from stock.stock_logic import record_movement

PASSWORD = "DemoPass@123"  # public demo password, only for local demo data


class Command(BaseCommand):
    help = "Create a demo tenant (safe to run many times)."

    @transaction.atomic
    def handle(self, *args, **options):
        if User.objects.filter(email="admin@demo.com").exists():
            self.stdout.write("Demo data already exists.")
            return

        company = Company.objects.create(name="Demo Traders")
        users = {
            role: User.objects.create_user(
                email=f"{role.lower()}@demo.com", password=PASSWORD,
                full_name=f"Demo {role.title()}", company=company, role=role,
            )
            for role in Role.values
        }
        admin = users[Role.ADMIN]

        main = Warehouse.objects.create(company=company, name="Kochi Main", location="Kochi")
        branch = Warehouse.objects.create(company=company, name="Kannur Branch", location="Kannur")
        supplier = Supplier.objects.create(company=company, name="Malabar Electronics")
        category = Category.objects.create(company=company, name="Electronics")

        # sku, name, cost, price, reorder level, bought, sold
        rows = [
            ("ARD-UNO", "Arduino Uno", 450, 650, 10, 40, 8),
            ("RPI-4", "Raspberry Pi 4", 4200, 5500, 5, 12, 9),
            ("IR-SEN", "IR Sensor", 35, 60, 50, 200, 40),
            ("ESP-8266", "NodeMCU ESP8266", 220, 350, 20, 25, 10),
            ("LED-STR", "LED Strip 1m", 120, 200, 15, 60, 5),
        ]
        for sku, name, cost, price, reorder, bought, sold in rows:
            product = Product.objects.create(
                company=company, category=category, sku=sku, name=name,
                cost_price=cost, selling_price=price, reorder_level=reorder,
            )
            record_movement(
                user=admin, movement_type="PURCHASE_IN", product=product,
                quantity=Decimal(bought), unit_cost=Decimal(cost), to_warehouse=main,
                supplier=supplier, reference=f"PO-{sku}",
            )
            record_movement(
                user=admin, movement_type="SALE_OUT", product=product,
                quantity=Decimal(sold), from_warehouse=main, reference=f"SO-{sku}",
            )
            record_movement(
                user=admin, movement_type="TRANSFER", product=product, quantity=Decimal(2),
                from_warehouse=main, to_warehouse=branch,
            )
        self.stdout.write(self.style.SUCCESS(f"Demo ready: admin@demo.com / {PASSWORD}"))
