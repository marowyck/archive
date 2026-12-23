# 9. A relation needs a sentence

**Status:** accepted

Models find relations that no document states, because two names are close or because they know the
subject from somewhere else.

**Decision.** A stated relation is stored only with its sentence, checked in the text by code. Names
that only appear together are a suspicion: computed on request, drawn apart, and never stored.

**Rules in code, not in the prompt.** The first try with granite4:micro on the sample documents gave
46 entities. Among them were quantities, headings and words such as "count". Asking for less in the
prompt was not enough, so the engine checks which kinds each relation can join and drops the rest.
The same documents then gave 34.

**In PostgreSQL.** The largest question is "what is next to this entity", which is one join. A graph
database would be one more service to run and to keep in step with the documents.

**Cost.** Relations that are spread over several sentences are lost. A missing relation is better
than an invented one.
