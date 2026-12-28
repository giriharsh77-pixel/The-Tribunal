# Turn 10J development log

Turn 10J strengthens the full-profile judge schema with five explicit question objects and
separate non-empty fact arrays for every reason and question. Validation feedback now identifies
paths such as `reasons[0].facts` and `questions[0].facts`. Isolation checks compare canonical
first attempts rather than treating authorized retry material as a new shared-input violation.

The latest live evidence remains partial: Mill failed structural validation; no live rerun was
performed.
