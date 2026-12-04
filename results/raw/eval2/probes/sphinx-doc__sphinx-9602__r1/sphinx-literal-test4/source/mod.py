import typing
@typing.overload
def foo(x: 'typing.Literal[True]') -> int: ...
def foo(x: bool):
    """foo impl"""
    return 1 if x else 'foo'
