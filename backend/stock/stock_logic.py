"""All stock changes go through record_movement(). Read this file first!"""

from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from rest_framework.exceptions import ValidationError

from .models import Product, StockLevel, StockMovement, audit


@transaction.atomic  # if anything below fails, EVERYTHING is undone
def record_movement(
    user, movement_type, product, quantity, from_warehouse=None, to_warehouse=None,
    unit_cost=None, supplier=None, reference="", note="",
):
    # 1. Check the input
    check_warehouses(movement_type, from_warehouse, to_warehouse)
    if quantity <= 0:
        raise ValidationError("Quantity must be greater than zero.")
    if supplier and movement_type != "PURCHASE_IN":
        raise ValidationError("A supplier can only be set on a purchase.")
    for item in [product, from_warehouse, to_warehouse, supplier]:
        if item and item.company_id != user.company_id:
            raise ValidationError("Item does not belong to your company.")

    # 2. Lock this product, so two people cannot sell the last item together
    product = Product.objects.select_for_update().get(id=product.id)
    if not product.is_active:
        raise ValidationError("This product is inactive.")

    # 3. Work out the cost
    current_cost = product.average_cost or product.cost_price
    if to_warehouse and not from_warehouse:  # new stock is coming in
        if unit_cost is None:
            if movement_type == "PURCHASE_IN":
                raise ValidationError("Unit cost is required for a purchase.")
            unit_cost = current_cost
        update_average_cost(product, quantity, unit_cost)
    else:  # stock going out, or moving between warehouses
        unit_cost = current_cost

    # 4. Change the stock
    if from_warehouse:
        change_stock(user, product, from_warehouse, -quantity)
    if to_warehouse:
        change_stock(user, product, to_warehouse, quantity)

    # 5. Write the history
    movement = StockMovement.objects.create(
        company=user.company, movement_type=movement_type, product=product,
        from_warehouse=from_warehouse, to_warehouse=to_warehouse, supplier=supplier,
        quantity=quantity, unit_cost=unit_cost, reference=reference, note=note,
        created_by=user,
    )
    audit(user, "stock.movement", f"{movement_type} {quantity} of {product.sku}")
    return movement


def check_warehouses(movement_type, source, destination):
    """source = 'from' warehouse, destination = 'to' warehouse."""
    if movement_type == "PURCHASE_IN" and (source or not destination):
        raise ValidationError("Purchase needs only a 'to' warehouse.")
    if movement_type == "SALE_OUT" and (destination or not source):
        raise ValidationError("Sale needs only a 'from' warehouse.")
    if movement_type == "TRANSFER" and (not source or not destination or source == destination):
        raise ValidationError("Transfer needs two different warehouses.")
    if movement_type in ["ADJUSTMENT", "RETURN"] and bool(source) == bool(destination):
        raise ValidationError("Choose exactly one: 'from' (stock out) or 'to' (stock in).")


def change_stock(user, product, warehouse, change):
    """Add `change` to the stock. A negative number removes stock."""
    level, created = StockLevel.objects.get_or_create(
        product=product, warehouse=warehouse, defaults={"company": user.company}
    )
    new_quantity = level.quantity + change
    if change < 0 and new_quantity < 0 and not user.company.allow_negative_stock:
        available = f"{level.quantity.normalize():f}"
        raise ValidationError(f"Not enough stock in {warehouse.name}. Available: {available}")
    level.quantity = new_quantity
    level.save()


def update_average_cost(product, new_quantity, new_cost):
    """Weighted average = total value / total quantity.

    Example: have 10 at 100, buy 10 at 200 -> (1000 + 2000) / 20 = 150
    """
    total = StockLevel.objects.filter(product=product).aggregate(total=Sum("quantity"))["total"]
    old_quantity = max(total or Decimal(0), Decimal(0))
    old_value = old_quantity * product.average_cost
    new_value = new_quantity * new_cost
    average = (old_value + new_value) / (old_quantity + new_quantity)
    product.average_cost = average.quantize(Decimal("0.0001"))  # 4 decimal places
    product.save()
