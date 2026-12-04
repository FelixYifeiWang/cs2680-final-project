import pytest
class MyFunction(pytest.Function):
    def reportinfo(self):
        return "ABCDE", 42, "custom"
def pytest_pycollect_makeitem(collector, name, obj):
    if name == "test_func":
        return MyFunction(name, parent=collector)