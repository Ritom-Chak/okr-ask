# Phase 2 results: which signals predict trouble within 4 weeks (RQ1)

Test split only. Mean over seeds [42, 43, 44]. Projects per run: 1500.
Model thresholds are set on val so that false alarm rate matches the strict rule. Precision, recall, caught and lead time are at that operating point. AUCs need no threshold.

## easy

| signals | model | ROC-AUC | PR-AUC | precision | recall | false alarm | projects caught | lead (weeks) |
|---|---|---|---|---|---|---|---|---|
| rules | rule_any | - | - | 0.080 | 0.692 | 0.530 | 1.000 | 3.157 |
| rules | rule_strict | - | - | 0.077 | 0.114 | 0.092 | 0.301 | 2.187 |
| structured | logistic | 0.776 ± 0.004 | 0.171 ± 0.006 | 0.203 | 0.371 | 0.096 | 0.672 | 2.247 |
| structured | boosting | 0.775 ± 0.004 | 0.199 ± 0.010 | 0.215 | 0.384 | 0.094 | 0.644 | 2.743 |
| comments_only | logistic | 0.660 ± 0.013 | 0.127 ± 0.013 | 0.148 | 0.235 | 0.090 | 0.485 | 2.100 |
| comments_only | boosting | 0.686 ± 0.018 | 0.149 ± 0.012 | 0.178 | 0.293 | 0.090 | 0.613 | 2.100 |
| combined | logistic | 0.785 ± 0.005 | 0.199 ± 0.025 | 0.210 | 0.398 | 0.099 | 0.726 | 2.267 |
| combined | boosting | 0.807 ± 0.007 | 0.244 ± 0.017 | 0.251 | 0.450 | 0.089 | 0.756 | 2.593 |

## default

| signals | model | ROC-AUC | PR-AUC | precision | recall | false alarm | projects caught | lead (weeks) |
|---|---|---|---|---|---|---|---|---|
| rules | rule_any | - | - | 0.079 | 0.673 | 0.556 | 1.000 | 3.180 |
| rules | rule_strict | - | - | 0.080 | 0.167 | 0.138 | 0.439 | 2.413 |
| structured | logistic | 0.720 ± 0.008 | 0.155 ± 0.016 | 0.159 | 0.388 | 0.145 | 0.685 | 2.623 |
| structured | boosting | 0.707 ± 0.031 | 0.152 ± 0.025 | 0.156 | 0.374 | 0.146 | 0.620 | 2.780 |
| comments_only | logistic | 0.605 ± 0.013 | 0.092 ± 0.012 | 0.106 | 0.232 | 0.139 | 0.470 | 2.470 |
| comments_only | boosting | 0.596 ± 0.018 | 0.097 ± 0.012 | 0.113 | 0.250 | 0.139 | 0.519 | 2.327 |
| combined | logistic | 0.723 ± 0.009 | 0.161 ± 0.022 | 0.158 | 0.380 | 0.144 | 0.725 | 2.520 |
| combined | boosting | 0.722 ± 0.020 | 0.167 ± 0.024 | 0.159 | 0.381 | 0.144 | 0.646 | 2.707 |

## hard

| signals | model | ROC-AUC | PR-AUC | precision | recall | false alarm | projects caught | lead (weeks) |
|---|---|---|---|---|---|---|---|---|
| rules | rule_any | - | - | 0.083 | 0.661 | 0.562 | 1.000 | 3.150 |
| rules | rule_strict | - | - | 0.083 | 0.197 | 0.169 | 0.492 | 2.450 |
| structured | logistic | 0.674 ± 0.010 | 0.143 ± 0.015 | 0.139 | 0.363 | 0.173 | 0.661 | 2.820 |
| structured | boosting | 0.663 ± 0.030 | 0.135 ± 0.026 | 0.134 | 0.334 | 0.167 | 0.577 | 2.767 |
| comments_only | logistic | 0.558 ± 0.011 | 0.085 ± 0.011 | 0.090 | 0.223 | 0.174 | 0.466 | 2.540 |
| comments_only | boosting | 0.558 ± 0.005 | 0.089 ± 0.009 | 0.092 | 0.232 | 0.176 | 0.539 | 2.570 |
| combined | logistic | 0.675 ± 0.015 | 0.141 ± 0.020 | 0.137 | 0.349 | 0.170 | 0.659 | 2.663 |
| combined | boosting | 0.666 ± 0.021 | 0.133 ± 0.022 | 0.135 | 0.354 | 0.177 | 0.613 | 2.770 |

## alt_generator

| signals | model | ROC-AUC | PR-AUC | precision | recall | false alarm | projects caught | lead (weeks) |
|---|---|---|---|---|---|---|---|---|
| rules | rule_any | - | - | 0.088 | 0.676 | 0.549 | 1.000 | 3.377 |
| rules | rule_strict | - | - | 0.110 | 0.206 | 0.130 | 0.526 | 2.493 |
| structured | logistic | 0.742 ± 0.015 | 0.189 ± 0.020 | 0.191 | 0.420 | 0.137 | 0.725 | 2.827 |
| structured | boosting | 0.712 ± 0.020 | 0.173 ± 0.020 | 0.175 | 0.385 | 0.140 | 0.648 | 2.903 |
| comments_only | logistic | 0.631 ± 0.023 | 0.121 ± 0.013 | 0.137 | 0.277 | 0.136 | 0.547 | 2.467 |
| comments_only | boosting | 0.629 ± 0.012 | 0.130 ± 0.013 | 0.148 | 0.320 | 0.143 | 0.587 | 2.680 |
| combined | logistic | 0.747 ± 0.021 | 0.200 ± 0.029 | 0.203 | 0.444 | 0.135 | 0.734 | 2.830 |
| combined | boosting | 0.740 ± 0.021 | 0.195 ± 0.028 | 0.190 | 0.426 | 0.141 | 0.711 | 2.867 |

## Sentiment model quality (correlation with the true tone of the comment)

| preset | seed | model train* | model val | model test | stand-in test |
|---|---|---|---|---|---|
| easy | 42 | 0.899 | 0.899 | 0.9 | 0.774 |
| easy | 43 | 0.898 | 0.904 | 0.902 | 0.777 |
| easy | 44 | 0.902 | 0.91 | 0.899 | 0.764 |
| default | 42 | 0.94 | 0.94 | 0.94 | 0.699 |
| default | 43 | 0.941 | 0.943 | 0.942 | 0.696 |
| default | 44 | 0.942 | 0.941 | 0.941 | 0.688 |
| hard | 42 | 0.961 | 0.961 | 0.961 | 0.65 |
| hard | 43 | 0.961 | 0.961 | 0.961 | 0.655 |
| hard | 44 | 0.961 | 0.96 | 0.96 | 0.651 |
| alt_generator | 42 | 0.946 | 0.946 | 0.946 | 0.718 |
| alt_generator | 43 | 0.946 | 0.948 | 0.948 | 0.722 |
| alt_generator | 44 | 0.946 | 0.946 | 0.946 | 0.713 |

*train scores are cross-fitted by project.

Reading notes: the data is synthetic and comment text is generated from templates by tone, so these numbers show how much each signal group can add when the signal is present, not how well it would do on real MyPrism data. Compare groups within a preset; compare presets to see how results move when the signal gets weaker (hard) or the generator changes (alt_generator).
