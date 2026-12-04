# lineno 0
class TestClass(object):
    def __getattr__(self, name):
        return "this is not an int"

    def test_foo(self):
        pass