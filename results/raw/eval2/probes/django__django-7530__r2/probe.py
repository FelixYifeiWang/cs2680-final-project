from django.apps import apps
from django.core.management import call_command
from django.test import SimpleTestCase, override_settings

import probe_router


class MakemigrationsRouterProbe(SimpleTestCase):
    @override_settings(DATABASE_ROUTERS=['probe_router.ProbeRouter'])
    def test_allow_migrate_pairs_are_app_local(self):
        probe_router.CALLS[:] = []
        call_command('makemigrations', verbosity=0)

        valid_models = {
            app_label: {model._meta.object_name for model in apps.get_app_config(app_label).get_models()}
            for app_label in {config.label for config in apps.get_app_configs()}
        }
        loop_calls = [call for call in probe_router.CALLS if 'makemigrations.py", line 111' in call[3] and 'makemigrations.py", line 112' in call[3]]
        self.assertTrue(loop_calls)
        for db, app_label, model_name, stack in loop_calls:
            self.assertIn(model_name, valid_models[app_label])
