"""Two small settings helpers used by the whole API."""

from django.db.models import ProtectedError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import exception_handler


class Pagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 100


def error_handler(exc, context):
    """Make every error look the same: {"error": {"message": "...", "details": ...}}"""
    if isinstance(exc, ProtectedError):
        message = "This record has history and cannot be deleted."
        return Response({"error": {"message": message, "details": {}}}, status=409)

    response = exception_handler(exc, context)
    if response is None:
        return None

    data = response.data
    if isinstance(data, list):  # e.g. ["Not enough stock"]
        message = data[0]
    elif "detail" in data:  # e.g. {"detail": "Not found."}
        message = data["detail"]
    else:  # e.g. {"sku": ["Already exists."]}
        field, problems = next(iter(data.items()))
        message = problems[0] if field == "non_field_errors" else f"{field}: {problems[0]}"

    response.data = {"error": {"message": str(message), "details": data}}
    return response
