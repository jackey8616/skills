"""Reference implementation for the asynchronous generation contract."""
import asyncio


class CacheClosed(RuntimeError):
    pass


class _Flight:
    def __init__(self):
        self.task = None
        self.waiters = 0
        self.abandoned = False


class SingleFlightCache:
    def __init__(self, ttl, clock):
        self.ttl = ttl
        self.clock = clock
        self._values = {}
        self._flights = {}
        self._workers = set()
        self._closed = False
        self._closing = None

    def _forget(self, task):
        self._workers.discard(task)
        if not task.cancelled():
            task.exception()

    async def _load(self, key, factory, flight):
        try:
            value = await factory()
            if (not self._closed and not flight.abandoned and flight.waiters > 0
                    and self._flights.get(key) is flight and self.ttl > 0):
                self._values[key] = (self.clock() + self.ttl, value)
            return value
        finally:
            if self._flights.get(key) is flight:
                self._flights.pop(key)

    async def get(self, key, factory):
        if self._closed:
            raise CacheClosed('cache closed')
        found = self._values.get(key)
        if found is not None and self.clock() < found[0]:
            return found[1]
        self._values.pop(key, None)
        flight = self._flights.get(key)
        if flight is None:
            flight = _Flight()
            flight.task = asyncio.create_task(self._load(key, factory, flight))
            self._flights[key] = flight
            self._workers.add(flight.task)
            flight.task.add_done_callback(self._forget)
        flight.waiters += 1
        try:
            return await asyncio.shield(flight.task)
        finally:
            flight.waiters -= 1
            if flight.waiters == 0 and not flight.task.done():
                flight.abandoned = True
                if self._flights.get(key) is flight:
                    self._flights.pop(key)
                flight.task.cancel()

    def invalidate(self, key):
        self._values.pop(key, None)
        flight = self._flights.pop(key, None)
        if flight is not None:
            flight.abandoned = True

    async def _drain(self, workers):
        for worker in workers:
            if not worker.done():
                worker.cancel()
        await asyncio.gather(*workers, return_exceptions=True)

    async def aclose(self):
        if self._closing is None:
            self._closed = True
            self._values.clear()
            for flight in self._flights.values():
                flight.abandoned = True
            self._flights.clear()
            self._closing = asyncio.create_task(self._drain(tuple(self._workers)))
        await asyncio.shield(self._closing)
