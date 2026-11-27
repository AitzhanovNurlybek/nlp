# Results — held-out splits

Macro F1 with a 95% bootstrap interval (1 000 resamples). `test` = held-out test split; `external` = our kept-aside set written in different words.

### urgency

| model | eval set | n | accuracy | macro P | macro R | macro F1 (95% CI) | emergency recall |
|---|---|---|---|---|---|---|---|
| majority | test | 936 | 0.446 | 0.149 | 0.333 | 0.205 (0.196–0.215) | 0.000 |
| majority | external | 680 | 0.394 | 0.131 | 0.333 | 0.188 (0.175–0.201) | 0.000 |
| baseline | test | 936 | 0.975 | 0.972 | 0.957 | 0.964 (0.947–0.979) | 0.901 |
| baseline | external | 680 | 0.707 | 0.748 | 0.711 | 0.721 (0.688–0.753) | 0.720 |
| transformer | test | 936 | 0.987 | 0.984 | 0.988 | 0.986 (0.977–0.994) | 0.991 |
| transformer | external | 680 | 0.729 | 0.818 | 0.737 | 0.743 (0.709–0.773) | 0.752 |

### doctor

| model | eval set | n | accuracy | macro P | macro R | macro F1 (95% CI) |
|---|---|---|---|---|---|---|
| majority | test | 2848 | 0.140 | 0.013 | 0.091 | 0.022 (0.021–0.024) |
| majority | external | 519 | 0.164 | 0.027 | 0.167 | 0.047 (0.039–0.055) |
| majority | test_ours | 825 | 0.141 | 0.023 | 0.167 | 0.041 (0.035–0.047) |
| majority | test_rumedtop3 | 731 | 0.223 | 0.020 | 0.091 | 0.033 (0.029–0.037) |
| majority | test_medqa | 1292 | 0.093 | 0.008 | 0.091 | 0.015 (0.013–0.018) |
| baseline | test | 2848 | 0.796 | 0.780 | 0.794 | 0.785 (0.769–0.800) |
| baseline | external | 519 | 0.782 | 0.836 | 0.783 | 0.802 (0.767–0.835) |
| baseline | test_ours | 825 | 0.973 | 0.985 | 0.974 | 0.980 (0.970–0.988) |
| baseline | test_rumedtop3 | 731 | 0.751 | 0.749 | 0.773 | 0.758 (0.723–0.790) |
| baseline | test_medqa | 1292 | 0.709 | 0.696 | 0.707 | 0.698 (0.673–0.722) |
| transformer | test | 2848 | 0.792 | 0.776 | 0.791 | 0.781 (0.764–0.795) |
| transformer | external | 519 | 0.748 | 0.762 | 0.747 | 0.752 (0.713–0.786) |
| transformer | test_ours | 825 | 0.972 | 0.976 | 0.974 | 0.975 (0.964–0.985) |
| transformer | test_rumedtop3 | 731 | 0.762 | 0.759 | 0.777 | 0.762 (0.725–0.796) |
| transformer | test_medqa | 1292 | 0.693 | 0.681 | 0.693 | 0.683 (0.657–0.707) |
