from typing_extensions import Literal


def f1(x: Literal[True]) -> int:
    return 1

def f2(x: Literal[False]) -> int:
    return 1

def f3(x: Literal[None]) -> int:
    return 1

def f4(x: Literal['abc']) -> int:
    return 1

def f5(x: Literal[1, 'a', None, True]) -> int:
    return 1
