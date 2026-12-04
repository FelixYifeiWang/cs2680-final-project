import pytest
def test_fail():
    raise ValueError()
def test_pass():
    pass
class TestClass(object):
    def test_skip(self):
        pytest.skip("hello")
def test_gen():
    def check(x):
        assert x == 1
    yield check, 0