# v4 per-class rates at the frozen thresholds

Calls with a correct answer, out of all calls on items whose label is yes (sensitivity) or no (specificity). A failed answer counts as wrong.

| Set | Judgment | Judge | Yes items | Sensitivity | Specificity |
|---|---|---|---|---|---|
| dev | j1 | jev | 9 | 27/27 | 309/309 |
| dev | j1 | oai | 9 | 27/27 | 303/309 |
| dev | j1 | llm-none | 9 | 27/27 | 300/309 |
| dev | j1 | llm-med | 9 | 27/27 | 306/309 |
| dev | j1 | rule | 9 | 8/9 | 103/103 |
| dev | j2 | jev | 3 | 9/9 | 39/51 |
| dev | j2 | oai | 3 | 9/9 | 48/51 |
| dev | j2 | llm-none | 3 | 6/9 | 43/51 |
| dev | j2 | llm-med | 3 | 9/9 | 50/51 |
| dev | j2 | rule | 3 | 2/3 | 14/17 |
| dev | j3 | jev | 3 | 9/9 | 324/327 |
| dev | j3 | oai | 3 | 9/9 | 327/327 |
| dev | j3 | llm-none | 3 | 7/9 | 322/327 |
| dev | j3 | llm-med | 3 | 9/9 | 320/327 |
| dev | j3 | rule | 3 | 3/3 | 109/109 |
| held-out | j1 | jev | 20 | 37/40 | 424/424 |
| held-out | j1 | oai | 20 | 38/40 | 424/424 |
| held-out | j1 | llm-none | 20 | 40/40 | 424/424 |
| held-out | j1 | llm-med | 20 | 40/40 | 424/424 |
| held-out | j1 | rule | 20 | 16/20 | 211/212 |
| held-out | j2 | jev | 1 | 0/2 | 43/74 |
| held-out | j2 | oai | 1 | 0/2 | 68/74 |
| held-out | j2 | llm-none | 1 | 0/2 | 58/74 |
| held-out | j2 | llm-med | 1 | 2/2 | 69/74 |
| held-out | j2 | rule | 1 | 0/1 | 35/37 |
| held-out | j3 | jev | 1 | 0/2 | 462/462 |
| held-out | j3 | oai | 1 | 0/2 | 462/462 |
| held-out | j3 | llm-none | 1 | 1/2 | 462/462 |
| held-out | j3 | llm-med | 1 | 1/2 | 460/462 |
| held-out | j3 | rule | 1 | 1/1 | 231/231 |
