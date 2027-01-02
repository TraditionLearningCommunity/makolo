from django.apps import AppConfig


class AccountsConfig(AppConfig):
    name = 'accounts'

    def ready(self):
        # Register the bounded SocialAccount deletion hook after models load.
        from . import merge_security_epoch  # noqa: F401
