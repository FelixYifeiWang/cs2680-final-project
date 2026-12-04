# Complementarity of independent attempts

Best-of-2 oracle versus one attempt and versus reject-once (R) at about the same budget. Task-level rates. The decision uses the development sets only.

| Set | Role | Tasks | One attempt | Best-of-2 oracle | R (continuation) | Discordant tasks | Cost: 2 attempts | Cost: R |
|---|---|---|---|---|---|---|---|---|
| dev | development (decision) | 5 | 1.000 | 1.000 | 1.000 | 0 | $0.062 | $0.100 |
| dev2 | development (decision) | 10 | 0.500 | 0.600 | 0.600 | 2 | $0.171 | $0.174 |
| heldout | held-out v1 (description only) | 20 | 0.650 | 0.750 | 0.725 | 4 | $0.143 | $0.154 |
| eval2 | eval2 (description only) | 20 | 0.675 | 0.700 | 0.750 | 1 | $0.125 | $0.140 |

## Discordant tasks (one attempt solved it, the other did not) and what R did on them

- dev2: `scikit-learn__scikit-learn-12973`: attempts --/ok; R ok/ok
- dev2: `sympy__sympy-12489`: attempts --/ok; R ok/ok
- heldout: `django__django-14787`: attempts ok/--; R ok/ok
- heldout: `scikit-learn__scikit-learn-13142`: attempts ok/--; R ok/ok
- heldout: `scikit-learn__scikit-learn-25102`: attempts ok/--; R ok/--
- heldout: `sympy__sympy-19040`: attempts ok/--; R ok/ok
- eval2: `matplotlib__matplotlib-20826`: attempts --/ok; R --/ok
