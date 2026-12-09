import logging

from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger(__name__)


class TaskTransitionError(Exception):
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY

    def __init__(self, message):
        super().__init__(message)
        self.message = message


def error_body(message, errors=None):
    return {"success": False, "message": message, "errors": errors}


def api_exception_handler(exc, context):
    if isinstance(exc, TaskTransitionError):
        return Response(error_body(exc.message, {"status": [exc.message]}), status=exc.status_code)

    if isinstance(exc, Http404):
        exc = exceptions.NotFound("Resource not found.")

    response = exception_handler(exc, context)
    if response is None:
        logger.exception("Unhandled API error", exc_info=exc)
        return Response(error_body("Server error."), status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    if isinstance(exc, exceptions.ValidationError):
        response.status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
        response.data = error_body("The given data was invalid.", response.data)
    else:
        detail = response.data.get("detail") if isinstance(response.data, dict) else None
        response.data = error_body(str(detail or "Request failed."))
    return response
