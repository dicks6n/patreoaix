from django.apps import AppConfig


class StoreConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'store'

    def ready(self):
        from django.contrib.auth.signals import user_logged_in
        from .applock import on_login
        user_logged_in.connect(on_login, dispatch_uid='px_applock_login')
        from django.contrib.auth.signals import user_login_failed
        from .security import on_login_failed, on_login_ok
        user_login_failed.connect(on_login_failed, dispatch_uid='px_login_failed')
        user_logged_in.connect(on_login_ok, dispatch_uid='px_login_ok')
        # history_pack/*.zip in the repo (gold 2009 → today + trained brains) installs itself on `migrate`
        from django.db.models.signals import post_migrate
        from .history import safe_install_packs
        post_migrate.connect(lambda sender, **kw: safe_install_packs() if sender.name == 'store' else None,
                             dispatch_uid='px_history_packs', weak=False)
