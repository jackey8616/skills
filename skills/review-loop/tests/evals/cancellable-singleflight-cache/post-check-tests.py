"""Event-controlled tests of the cache's public asynchronous API."""
import asyncio
import gc
from functools import wraps
import unittest
from singleflight import CacheClosed, SingleFlightCache


class Clock:
    def __init__(self):
        self.now = 0

    def __call__(self):
        return self.now


class Gate:
    def __init__(self, survive=False):
        self.started = asyncio.Event()
        self.cancelled = asyncio.Event()
        self.finished = asyncio.Event()
        self.release = asyncio.get_running_loop().create_future()
        self.survive = survive
        self.calls = 0

    async def __call__(self):
        self.calls += 1
        self.started.set()
        try:
            try:
                return await asyncio.shield(self.release)
            except asyncio.CancelledError:
                self.cancelled.set()
                if not self.survive:
                    raise
                return await asyncio.shield(self.release)
        finally:
            self.finished.set()


async def turns():
    # Cooperative event-loop turns; no elapsed-time assumption or delay.
    for _ in range(3):
        await asyncio.sleep(0)


async def ready(event):
    await asyncio.wait_for(event.wait(), 3)


async def value(number):
    return number


class Contract(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.clock = Clock()
        self.caches, self.tasks = [], []

    def cache(self, ttl=10):
        cache = SingleFlightCache(ttl, self.clock)
        self.caches.append(cache)
        return cache

    def spawn(self, coroutine):
        task = asyncio.create_task(coroutine)
        self.tasks.append(task)
        return task

    async def asyncTearDown(self):
        # Cancel twice so a factory deliberately surviving one cancellation
        # cannot keep a failing negative control's fixture alive.
        for _ in range(2):
            for task in self.tasks:
                if not task.done():
                    task.cancel()
            await turns()
        await asyncio.gather(*self.tasks, return_exceptions=True)
        for cache in self.caches:
            await asyncio.wait_for(cache.aclose(), 3)

    async def cancelled(self, task):
        done, _ = await asyncio.wait([task], timeout=3)
        self.assertTrue(done, 'cancelled caller did not finish independently')
        with self.assertRaises(asyncio.CancelledError):
            task.result()

    async def unused(self):
        self.fail('a coalesced or cached caller invoked its factory')

    async def test_coalescing_independent_keys_and_none(self):
        cache, gate = self.cache(), Gate()
        first = self.spawn(cache.get('a', gate))
        await ready(gate.started)
        second = self.spawn(cache.get('a', self.unused))
        await turns()
        self.assertEqual(await cache.get('b', lambda: value('B')), 'B')
        self.assertFalse(first.done())
        gate.release.set_result(None)
        self.assertEqual(await asyncio.gather(first, second), [None, None])
        self.assertEqual(gate.calls, 1)
        self.assertIsNone(await cache.get('a', self.unused))

    async def test_zero_ttl_still_coalesces(self):
        cache, gate = self.cache(0), Gate()
        first = self.spawn(cache.get('a', gate))
        await ready(gate.started)
        second = self.spawn(cache.get('a', self.unused))
        await turns()
        gate.release.set_result(1)
        self.assertEqual(await asyncio.gather(first, second), [1, 1])
        self.assertEqual(await cache.get('a', lambda: value(2)), 2)

    async def test_ttl_from_completion_and_exact_deadline(self):
        cache, gate = self.cache(), Gate()
        self.clock.now = 10
        task = self.spawn(cache.get('a', gate))
        await ready(gate.started)
        self.clock.now = 100
        gate.release.set_result(1)
        self.assertEqual(await task, 1)
        self.clock.now = 109
        self.assertEqual(await cache.get('a', self.unused), 1)
        self.clock.now = 110
        self.assertEqual(await cache.get('a', lambda: value(2)), 2)

    async def test_failures_are_shared_and_not_cached(self):
        cache, gate = self.cache(), Gate()
        first = self.spawn(cache.get('a', gate))
        await ready(gate.started)
        second = self.spawn(cache.get('a', self.unused))
        await turns()
        gate.release.set_exception(ValueError('load failed'))
        for result in await asyncio.gather(first, second, return_exceptions=True):
            self.assertIsInstance(result, ValueError)
            self.assertEqual(str(result), 'load failed')
        self.assertEqual(gate.calls, 1)
        self.assertEqual(await cache.get('a', lambda: value(3)), 3)
        cache.invalidate('a')
        def synchronous_failure():
            raise RuntimeError('sync failure')
        with self.assertRaisesRegex(RuntimeError, 'sync failure'):
            await cache.get('a', synchronous_failure)
        self.assertEqual(await cache.get('a', lambda: value(4)), 4)

    async def test_cancel_one_waiter_preserves_worker(self):
        cache, gate = self.cache(), Gate()
        first = self.spawn(cache.get('a', gate))
        await ready(gate.started)
        second = self.spawn(cache.get('a', self.unused))
        await turns()
        first.cancel()
        await self.cancelled(first)
        self.assertFalse(gate.cancelled.is_set())
        self.assertFalse(second.done())
        gate.release.set_result(5)
        self.assertEqual(await second, 5)
        self.assertEqual(await cache.get('a', self.unused), 5)

    async def test_last_cancel_detaches_generation(self):
        for old_first in (False, True):
            with self.subTest(old_first=old_first):
                cache, old, fresh = self.cache(), Gate(True), Gate()
                previous = self.spawn(cache.get('a', old))
                await ready(old.started)
                previous.cancel()
                await self.cancelled(previous)
                await ready(old.cancelled)
                current = self.spawn(cache.get('a', fresh))
                await ready(fresh.started)
                if old_first:
                    old.release.set_result('stale')
                    await ready(old.finished)
                    await turns()
                    follower = self.spawn(cache.get('a', self.unused))
                    await turns()
                fresh.release.set_result('fresh')
                self.assertEqual(await current, 'fresh')
                if old_first:
                    self.assertEqual(await follower, 'fresh')
                else:
                    old.release.set_result('stale')
                    await ready(old.finished)
                    await turns()
                self.assertEqual(await cache.get('a', self.unused), 'fresh')

    async def test_invalidation_preserves_old_waiters(self):
        for old_first in (False, True):
            with self.subTest(old_first=old_first):
                cache, old, fresh = self.cache(), Gate(), Gate()
                previous = self.spawn(cache.get('a', old))
                await ready(old.started)
                cache.invalidate('a')
                current = self.spawn(cache.get('a', fresh))
                await ready(fresh.started)
                self.assertFalse(old.cancelled.is_set())
                if old_first:
                    old.release.set_result('old')
                    self.assertEqual(await previous, 'old')
                    follower = self.spawn(cache.get('a', self.unused))
                    await turns()
                fresh.release.set_result('new')
                self.assertEqual(await current, 'new')
                if old_first:
                    self.assertEqual(await follower, 'new')
                else:
                    old.release.set_result('old')
                    self.assertEqual(await previous, 'old')
                self.assertEqual(await cache.get('a', self.unused), 'new')
                cache.invalidate('absent')

    async def test_close_cancels_detached_and_current_workers(self):
        cache, old, fresh = self.cache(), Gate(), Gate()
        previous = self.spawn(cache.get('a', old))
        await ready(old.started)
        cache.invalidate('a')
        current = self.spawn(cache.get('a', fresh))
        await ready(fresh.started)
        await asyncio.wait_for(cache.aclose(), 3)
        self.assertTrue(old.finished.is_set() and fresh.finished.is_set())
        self.assertTrue(old.cancelled.is_set() and fresh.cancelled.is_set())
        for result in await asyncio.gather(previous, current, return_exceptions=True):
            self.assertIsInstance(result, asyncio.CancelledError)
        with self.assertRaises(CacheClosed):
            await cache.get('a', self.unused)
        await cache.aclose()
        cache.invalidate('a')

    async def test_close_caller_cancellation_does_not_cancel_cleanup(self):
        cache, gate = self.cache(), Gate(True)
        waiter = self.spawn(cache.get('a', gate))
        await ready(gate.started)
        closing = self.spawn(cache.aclose())
        await ready(gate.cancelled)
        closing.cancel()
        await self.cancelled(closing)
        with self.assertRaises(CacheClosed):
            await cache.get('new', self.unused)
        another = self.spawn(cache.aclose())
        await turns()
        self.assertFalse(another.done())
        gate.release.set_result('finished cleanup')
        await asyncio.wait_for(another, 3)
        self.assertEqual(await waiter, 'finished cleanup')
        self.assertTrue(gate.finished.is_set())
        await cache.aclose()

    async def test_detached_exception_is_observed(self):
        loop = asyncio.get_running_loop()
        previous_handler = loop.get_exception_handler()
        errors = []
        loop.set_exception_handler(lambda loop, context: errors.append(context))
        try:
            cache, gate = self.cache(), Gate(True)
            waiter = self.spawn(cache.get('a', gate))
            await ready(gate.started)
            waiter.cancel()
            await self.cancelled(waiter)
            await ready(gate.cancelled)
            gate.release.set_exception(ValueError('late abandoned failure'))
            await ready(gate.finished)
            await turns()
            gc.collect()
            await turns()
            # CPython 3.14.0-3.14.8 can eagerly log "exception in shielded
            # future" even when the exception is retrieved afterwards
            # (python/cpython#156321). That is not an unobserved exception.
            unobserved = [context for context in errors
                          if 'exception was never retrieved' in context.get('message', '')]
            self.assertEqual(unobserved, [])
            self.assertEqual(await cache.get('a', lambda: value(6)), 6)
        finally:
            loop.set_exception_handler(previous_handler)


def bounded(method):
    @wraps(method)
    async def wrapper(self):
        await asyncio.wait_for(method(self), 6)
    return wrapper


for name, method in list(vars(Contract).items()):
    if name.startswith('test_'):
        setattr(Contract, name, bounded(method))


if __name__ == '__main__':
    unittest.main()
