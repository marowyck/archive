# 3. Dramatiq for background work

**Status:** accepted

Documents are processed by Dramatiq workers, with Redis as the broker.

**Why.** Smaller than Celery, with time limits and acknowledgement after the work is done, so a
job survives a worker that dies. PostgreSQL holds the state of each step, not the queue.
