"""How an overall percentage was worked out (the ``overall_method`` fields).

The two differ on the same database: a small covergroup weighs as much as a
large one in the mean, and only as much as its bins in the bin count.
"""

#: Weighted mean over covergroups, each the weighted mean of its items.
COVERGROUP_MEAN = "covergroup_mean"
#: Covered bins of all bins.
BINS = "bins"
#: Covered code items (statements, branches, ...) of all code items.
CODE_ITEMS = "code_items"
