# Task selection

Dataset `princeton-nlp/SWE-bench_Verified` split `test` (500 rows, fingerprint `1fdfd21ba2621130`), seed 2680.
Dev: 5 tasks from pytest-dev/pytest, psf/requests (repository-disjoint from held-out), quota (2, 3, 0) over ('<15 min fix', '15 min - 1 hour', '1-4 hours').
Held-out: quota (8, 10, 2), at most 6 per repository; pilot = first (4, 5, 1) per stratum.
Reserves: quota (4, 5, 1), same cap; they replace held-out tasks whose image fails, same stratum, in order.
Selected before any agent run. Only instance id, repository and difficulty were used.

## dev (5)

-  0 `psf__requests-1142` psf/requests, <15 min fix
-  1 `pytest-dev__pytest-7432` pytest-dev/pytest, <15 min fix
-  2 `pytest-dev__pytest-7324` pytest-dev/pytest, 15 min - 1 hour
-  3 `pytest-dev__pytest-5631` pytest-dev/pytest, 15 min - 1 hour
-  4 `pytest-dev__pytest-7571` pytest-dev/pytest, 15 min - 1 hour

## heldout (20)

-  0 `sphinx-doc__sphinx-7462` sphinx-doc/sphinx, <15 min fix (pilot)
-  1 `django__django-14404` django/django, <15 min fix (pilot)
-  2 `django__django-14787` django/django, <15 min fix (pilot)
-  3 `django__django-14752` django/django, <15 min fix (pilot)
-  4 `django__django-15569` django/django, <15 min fix
-  5 `scikit-learn__scikit-learn-13142` scikit-learn/scikit-learn, <15 min fix
-  6 `django__django-15572` django/django, <15 min fix
-  7 `django__django-13551` django/django, <15 min fix
-  8 `sympy__sympy-19040` sympy/sympy, 15 min - 1 hour (pilot)
-  9 `pylint-dev__pylint-4661` pylint-dev/pylint, 15 min - 1 hour (pilot)
- 10 `matplotlib__matplotlib-23412` matplotlib/matplotlib, 15 min - 1 hour (pilot)
- 11 `matplotlib__matplotlib-23314` matplotlib/matplotlib, 15 min - 1 hour (pilot)
- 12 `astropy__astropy-14365` astropy/astropy, 15 min - 1 hour (pilot)
- 13 `astropy__astropy-12907` astropy/astropy, 15 min - 1 hour
- 14 `pydata__xarray-3677` pydata/xarray, 15 min - 1 hour
- 15 `pydata__xarray-4966` pydata/xarray, 15 min - 1 hour
- 16 `astropy__astropy-13033` astropy/astropy, 15 min - 1 hour
- 17 `pydata__xarray-7233` pydata/xarray, 15 min - 1 hour
- 18 `scikit-learn__scikit-learn-25102` scikit-learn/scikit-learn, 1-4 hours (pilot)
- 19 `pylint-dev__pylint-4551` pylint-dev/pylint, 1-4 hours

## reserve (10)

-  0 `sympy__sympy-16886` sympy/sympy, <15 min fix
-  1 `sphinx-doc__sphinx-9258` sphinx-doc/sphinx, <15 min fix
-  2 `sympy__sympy-20916` sympy/sympy, <15 min fix
-  3 `django__django-14089` django/django, <15 min fix
-  4 `sphinx-doc__sphinx-9673` sphinx-doc/sphinx, 15 min - 1 hour
-  5 `astropy__astropy-8707` astropy/astropy, 15 min - 1 hour
-  6 `matplotlib__matplotlib-26291` matplotlib/matplotlib, 15 min - 1 hour
-  7 `astropy__astropy-14508` astropy/astropy, 15 min - 1 hour
-  8 `matplotlib__matplotlib-24627` matplotlib/matplotlib, 15 min - 1 hour
-  9 `sphinx-doc__sphinx-9229` sphinx-doc/sphinx, 1-4 hours
