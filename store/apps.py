from django.apps import AppConfig


class StoreConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'store'

    def ready(self):
        from django.contrib.auth.signals import user_logged_in
        from .applock import on_login
        user_logged_in.connect(on_login, dispatch_uid='px_applock_login')
