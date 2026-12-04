import typing
@typing.overload
def foo(x: 'typing.Literal[True]') -> int: ...
@typing.overload
def bar(x: 'typing.Literal[False]') -> int: ...
@typing.overload
def baz(x: 'typing.Literal[None]') -> int: ...
@typing.overload
def qux(x: 'typing.Literal[1]') -> int: ...
@typing.overload
def quux(x: 'typing.Literal["abc"]') -> int: ...
@typing.overload
def nested(x: 'typing.Literal[typing.Literal[True]]') -> int: ...
def foo(x: bool):
    """foo impl"""
    return 1 if x else 'foo'
def bar(x: bool):
    """bar impl"""
    return 1 if x else 'bar'
def baz(x):
    """baz impl"""
    return 1
def qux(x):
    """qux impl"""
    return 1
def quux(x):
    """quux impl"""
    return 1
def nested(x):
    """nested impl"""
    return 1
