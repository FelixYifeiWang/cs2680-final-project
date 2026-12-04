# Task selection v2

Seed 2681. Pool: Verified test split minus the 35 v1 tasks (dev, held-out, reserves) and minus '>4 hours'. Selected before any v2 run, from instance id, repository and difficulty only.
dev2 (screening): quota (2, 5, 3) over ('<15 min fix', '15 min - 1 hour', '1-4 hours'), at most 3 per repository.
eval2 (fresh evaluation): quota (8, 10, 2), at most 6 per repository, as v1 held-out.
Boundary condition: difficulty: '<15 min fix' versus the two harder strata (pre-registered for v2).

## dev2 (10)

-  0 `django__django-11179` django/django, <15 min fix
-  1 `django__django-13741` django/django, <15 min fix
-  2 `django__django-11790` django/django, 15 min - 1 hour
-  3 `sympy__sympy-22456` sympy/sympy, 15 min - 1 hour
-  4 `scikit-learn__scikit-learn-12973` scikit-learn/scikit-learn, 15 min - 1 hour
-  5 `matplotlib__matplotlib-23299` matplotlib/matplotlib, 15 min - 1 hour
-  6 `sphinx-doc__sphinx-8551` sphinx-doc/sphinx, 15 min - 1 hour
-  7 `sympy__sympy-12489` sympy/sympy, 1-4 hours
-  8 `astropy__astropy-13398` astropy/astropy, 1-4 hours
-  9 `pylint-dev__pylint-8898` pylint-dev/pylint, 1-4 hours

## eval2 (20)

-  0 `astropy__astropy-7166` astropy/astropy, <15 min fix
-  1 `django__django-10097` django/django, <15 min fix
-  2 `django__django-16333` django/django, <15 min fix
-  3 `django__django-15380` django/django, <15 min fix
-  4 `matplotlib__matplotlib-23476` matplotlib/matplotlib, <15 min fix
-  5 `pytest-dev__pytest-6202` pytest-dev/pytest, <15 min fix
-  6 `django__django-13089` django/django, <15 min fix
-  7 `pallets__flask-5014` pallets/flask, <15 min fix
-  8 `django__django-12774` django/django, 15 min - 1 hour
-  9 `django__django-7530` django/django, 15 min - 1 hour
- 10 `pydata__xarray-3305` pydata/xarray, 15 min - 1 hour
- 11 `pydata__xarray-4695` pydata/xarray, 15 min - 1 hour
- 12 `sphinx-doc__sphinx-9602` sphinx-doc/sphinx, 15 min - 1 hour
- 13 `matplotlib__matplotlib-20826` matplotlib/matplotlib, 15 min - 1 hour
- 14 `pylint-dev__pylint-6386` pylint-dev/pylint, 15 min - 1 hour
- 15 `matplotlib__matplotlib-24970` matplotlib/matplotlib, 15 min - 1 hour
- 16 `pydata__xarray-6938` pydata/xarray, 15 min - 1 hour
- 17 `matplotlib__matplotlib-24026` matplotlib/matplotlib, 15 min - 1 hour
- 18 `astropy__astropy-14369` astropy/astropy, 1-4 hours
- 19 `sympy__sympy-18199` sympy/sympy, 1-4 hours
