# Check of 20 random figures by eye

Done by a person on 17 December 2026. Each label, year and figure listed in `facts.txt` was compared with a cut-out of the PDF page. The sample was drawn with a seed fixed beforehand.

| Result | Figures |
|---|---|
| right | 19: all except number 8 |
| wrong | number 8, MOL 2025, page 201. The figure 482,821 is right, the label is not: printed is "Profit/(Loss) before tax from continuing operation", read was the same with "discontinued operation" at the end |

The person was told that at least one label was wrong, but not which. The program had reported the same line by itself, see `facts.txt`.

**Repaired on the same day (T13).** The second parser reads the label of number 8 as "Profit/(Loss) before tax from continuing operation", which is what the person wrote down. `test_all_figures_are_there_after_the_second_reading` checks this.
