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
    return 1 if x else 'foo'
def bar(x: bool):
    return 1 if x else 'bar'
def baz(x):
    return 1
def qux(x):
    return 1
def quux(x):
    return 1
def nested(x):
    return 1
