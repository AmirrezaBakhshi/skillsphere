from rest_framework.throttling import AnonRateThrottle


class LoginRateThrottle(AnonRateThrottle):
    scope = "auth_login"


class RegistrationRateThrottle(AnonRateThrottle):
    scope = "auth_register"


class GoogleLoginRateThrottle(AnonRateThrottle):
    scope = "auth_google"


class RefreshRateThrottle(AnonRateThrottle):
    scope = "auth_refresh"


class LogoutRateThrottle(AnonRateThrottle):
    scope = "auth_logout"
