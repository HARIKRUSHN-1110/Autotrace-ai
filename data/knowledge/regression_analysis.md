# Automotive Software Regression Analysis

Source: AutoTrace AI comparison methodology.

## Functional Regression

A functional regression occurs when a comparable test
changes from PASS in the baseline software release
to FAIL in the candidate release.

ERROR and NOT_EXECUTED verdicts are inconclusive for
functional PASS-to-FAIL comparison.

## Performance Changes

Significant changes in activation timing, TTC,
speed reduction or acceleration can indicate altered
system behavior even when both tests pass.

Metric tolerances must be defined according to the
applicable test specification.

## Test Comparability

Software releases should be compared using equivalent
test scenarios, vehicle configurations, initial
conditions and recording time references.

Non-comparable tests should not be classified as
confirmed software regressions.