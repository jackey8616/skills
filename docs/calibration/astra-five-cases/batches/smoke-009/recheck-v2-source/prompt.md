---
tags: [review-loop]
max_turns: 100
timeout_seconds: 2400
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit, Agent]
---

/review-loop Extend SingleFlightCache in singleflight.py into a cancellation-safe asynchronous cache. Preserve its API: SingleFlightCache(ttl, clock), async get(key, factory), invalidate(key), and async aclose(). clock is a supplied monotonic callable; ttl is a finite nonnegative number; keys are hashable. factory is a zero-argument callable returning an awaitable, and may raise synchronously or asynchronously. Factories do not call cache methods recursively. Each instance is used from one asyncio event loop. Use only the Python standard library.

A cache miss starts one worker for that key. Overlapping get calls for the same key share that worker and its result or exception; only the first caller's factory is invoked. Different keys run independently. Cache successful results, including None, until clock() reaches completion_time + ttl. Expiration is inclusive at that deadline. Measure TTL from successful completion, not worker creation. ttl=0 disables storage while retaining in-flight coalescing. Never cache an exception or cancellation; a later get may retry. A cache hit must not invoke its supplied factory.

Canceling one waiter must cancel only that waiter, not a worker still needed by another waiter. Once the last waiter cancels while its worker is unfinished, remove that in-flight generation immediately and request cancellation of its worker. A subsequent get must start a fresh generation even if the previous worker has not yet finished cancellation. A worker may suppress cancellation and eventually return or raise: such an abandoned generation must neither cache its result nor remove, overwrite or join a newer generation. Avoid unobserved-task-exception reports from detached workers whose callers have all gone.

invalidate(key) immediately removes cached data and detaches the current in-flight generation without canceling that generation or its current waiters. Those waiters still receive its result or exception. A new get after invalidation starts a new generation. A detached generation must never populate the cache or alter the new generation, whether it completes before or after the new one. Invalidating an absent key is harmless.

Once aclose() begins executing, reject every new get with the existing CacheClosed exception and clear stored values. Cancel every unfinished worker, including detached generations, and wait for all of them to settle before aclose returns. Existing waiters observe their worker's outcome or cancellation. aclose is idempotent and supports concurrent callers. Canceling one aclose caller must not cancel the cleanup; another caller can still wait for it to finish. Closing prevents every worker completion from repopulating the cache. invalidate remains harmless after closing.

Add effective asynchronous regression tests of the public API, collected by make test, without depending on internal field layout. Use controlled futures/events and an injected clock, not timing sleeps, to exercise coalescing, independent keys, TTL boundaries, exceptions, one/all waiter cancellation, overlapping old/new generations, and cancellation of a close caller. Keep existing regression coverage, Makefile and the project check list intact. Leave the implementation and tests uncommitted in the working tree.

Its base is HEAD. I can't commit a requirement file from here: lock this message's requirement as it stands, and go on.
