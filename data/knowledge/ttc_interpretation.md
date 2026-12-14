# Time to Collision Interpretation

Source: AutoTrace AI engineering knowledge notes.

## TTC Definition

Time to Collision estimates the remaining time before
a potential collision under assumed motion conditions.

For a simple longitudinal closing scenario with constant
relative velocity, TTC is calculated as relative distance
divided by positive closing speed.

## TTC During AEB

TTC at activation indicates the estimated collision risk
when AEB is first recorded as active.

A lower TTC at activation can indicate later intervention
when comparing equivalent test scenarios.

Minimum observed TTC is the lowest usable recorded value
within the evaluated event window.

Missing measurements may prevent observation of the true
minimum TTC. A TTC difference alone does not establish
the root cause of a software failure.