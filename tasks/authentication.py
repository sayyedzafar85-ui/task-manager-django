import hashlib
import hmac

from django.conf import settings
from django.utils import timezone
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed

from .models import PersonalAccessToken, User


class SanctumTokenAuthentication(BaseAuthentication):
    # Sanctum tokens look like "<id>|<secret>", the table stores sha256(secret)
    keyword = "Bearer"

    def authenticate(self, request):
        header = get_authorization_header(request).decode("utf-8", errors="ignore").split()
        if not header or header[0].lower() != self.keyword.lower():
            return None
        if len(header) != 2:
            raise AuthenticationFailed("Invalid Authorization header.")

        token_id, _, secret = header[1].partition("|")
        if not token_id.isdigit() or not secret:
            raise AuthenticationFailed("Invalid token.")

        token = PersonalAccessToken.objects.filter(
            pk=int(token_id), tokenable_type=settings.SANCTUM_TOKENABLE_TYPE
        ).first()
        hashed = hashlib.sha256(secret.encode()).hexdigest()
        if token is None or not hmac.compare_digest(token.token, hashed):
            raise AuthenticationFailed("Invalid token.")
        if token.expires_at and token.expires_at <= timezone.now():
            raise AuthenticationFailed("Token has expired.")

        user = User.objects.filter(pk=token.tokenable_id).first()
        if user is None:
            raise AuthenticationFailed("Invalid token.")
        return user, token

    def authenticate_header(self, request):
        return self.keyword
