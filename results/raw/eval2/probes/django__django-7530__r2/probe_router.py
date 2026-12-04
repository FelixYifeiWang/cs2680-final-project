import traceback
CALLS = []

class ProbeRouter(object):
    def allow_migrate(self, db, app_label, model_name=None, **hints):
        if len(CALLS) < 5:
            CALLS.append((db, app_label, model_name, ''.join(traceback.format_stack(limit=6))))
        return False
