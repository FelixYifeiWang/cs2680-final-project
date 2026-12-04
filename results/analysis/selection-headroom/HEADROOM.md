# Headroom for selecting the final patch (first versus revised)

Oracle = pick whichever patch is correct when either is. Task-level rates (repeats averaged). Counts are units. The decision uses the development sets only; held-out sets are listed for description.

## Development sets (decision)

| Set | Arm | Units | Patch changed | First ok, revised wrong | First wrong, revised ok | First | Revised | Oracle | Oracle - best fixed |
|---|---|---|---|---|---|---|---|---|---|
| dev | B-jev | 10 | 4 | 0 | 0 | 1.000 | 1.000 | 1.000 | +0.000 |
| dev | B-oai | 10 | 3 | 0 | 0 | 1.000 | 1.000 | 1.000 | +0.000 |
| dev | C-jev | 10 | 2 | 0 | 0 | 1.000 | 1.000 | 1.000 | +0.000 |
| dev | C-oai | 10 | 2 | 0 | 0 | 1.000 | 1.000 | 1.000 | +0.000 |
| dev | D-jev | 10 | 4 | 1 | 0 | 1.000 | 0.900 | 1.000 | +0.000 |
| dev | D-oai | 10 | 2 | 0 | 0 | 1.000 | 1.000 | 1.000 | +0.000 |
| dev | R | 10 | 6 | 0 | 0 | 1.000 | 1.000 | 1.000 | +0.000 |
| dev | oracle over first + every revised candidate | | | | | | | 1.000 | |
| dev2 | E2 | 20 | 2 | 0 | 0 | 0.500 | 0.500 | 0.500 | +0.000 |
| dev2 | F | 20 | 2 | 0 | 0 | 0.500 | 0.500 | 0.500 | +0.000 |
| dev2 | FR | 20 | 14 | 0 | 2 | 0.500 | 0.600 | 0.600 | +0.000 |
| dev2 | K | 20 | 5 | 1 | 1 | 0.500 | 0.500 | 0.550 | +0.050 |
| dev2 | K0 | 20 | 3 | 0 | 1 | 0.500 | 0.550 | 0.550 | +0.000 |
| dev2 | R | 20 | 18 | 0 | 2 | 0.500 | 0.600 | 0.600 | +0.000 |
| dev2 | R2 | 20 | 19 | 0 | 2 | 0.500 | 0.600 | 0.600 | +0.000 |
| dev2 | RK | 20 | 17 | 0 | 1 | 0.500 | 0.550 | 0.550 | +0.000 |
| dev2 | X | 20 | 3 | 0 | 0 | 0.500 | 0.500 | 0.500 | +0.000 |
| dev2 | oracle over first + every revised candidate | | | | | | | 0.650 | |

## Held-out sets (description only)

| Set | Arm | Units | Patch changed | First ok, revised wrong | First wrong, revised ok | First | Revised | Oracle | Oracle - best fixed |
|---|---|---|---|---|---|---|---|---|---|
| heldout | B-jev | 40 | 15 | 0 | 2 | 0.650 | 0.700 | 0.700 | +0.000 |
| heldout | B-oai | 40 | 16 | 0 | 1 | 0.650 | 0.675 | 0.675 | +0.000 |
| heldout | C-jev | 40 | 13 | 0 | 0 | 0.650 | 0.650 | 0.650 | +0.000 |
| heldout | C-oai | 40 | 11 | 0 | 1 | 0.650 | 0.675 | 0.675 | +0.000 |
| heldout | D-jev | 40 | 14 | 0 | 1 | 0.650 | 0.675 | 0.675 | +0.000 |
| heldout | D-oai | 40 | 13 | 0 | 0 | 0.650 | 0.650 | 0.650 | +0.000 |
| heldout | R | 40 | 29 | 0 | 3 | 0.650 | 0.725 | 0.725 | +0.000 |
| heldout | oracle over first + every revised candidate | | | | | | | 0.725 | |
| eval2 | E2 | 40 | 3 | 0 | 0 | 0.675 | 0.675 | 0.675 | +0.000 |
| eval2 | FR | 40 | 19 | 0 | 0 | 0.675 | 0.675 | 0.675 | +0.000 |
| eval2 | K | 40 | 5 | 0 | 1 | 0.675 | 0.700 | 0.700 | +0.000 |
| eval2 | K0 | 40 | 4 | 0 | 0 | 0.675 | 0.675 | 0.675 | +0.000 |
| eval2 | R | 40 | 27 | 0 | 3 | 0.675 | 0.750 | 0.750 | +0.000 |
| eval2 | R2 | 40 | 35 | 2 | 3 | 0.675 | 0.700 | 0.750 | +0.050 |
| eval2 | RK | 40 | 28 | 2 | 2 | 0.675 | 0.675 | 0.725 | +0.050 |
| eval2 | oracle over first + every revised candidate | | | | | | | 0.775 | |

