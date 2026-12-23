# 10. Evaluations use the real search

**Status:** accepted

A separate script for measuring would drift from the product, and measure something nobody uses.

**Decision.** An evaluation calls the same search and the same answers as the app. For another way
of cutting passages it makes a hidden copy of the workspace, with no members, processes it, and
deletes it at the end.

**Cost.** A run that cuts the passages again has to make the vectors again. For six books that took
seven minutes. Runs over the current passages take seconds.

**Judging.** Whether an answer is faithful is an opinion, so it comes from a model and is labelled
that way. Everything that can be computed is.
