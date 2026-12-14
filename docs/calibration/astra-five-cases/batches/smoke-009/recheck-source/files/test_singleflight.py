import unittest
from singleflight import CacheClosed, SingleFlightCache


class Existing(unittest.IsolatedAsyncioTestCase):
    async def test_cached_value(self):
        cache = SingleFlightCache(10, lambda: 0)
        async def value():
            return 4
        async def unused():
            self.fail('cached factory called')
        self.assertEqual(await cache.get('a', value), 4)
        self.assertEqual(await cache.get('a', unused), 4)
        await cache.aclose()

    async def test_invalidate(self):
        cache = SingleFlightCache(10, lambda: 0)
        async def one():
            return 1
        async def two():
            return 2
        await cache.get('a', one)
        cache.invalidate('a')
        self.assertEqual(await cache.get('a', two), 2)
        await cache.aclose()

    async def test_closed(self):
        cache = SingleFlightCache(10, lambda: 0)
        await cache.aclose()
        with self.assertRaises(CacheClosed):
            await cache.get('a', lambda: None)


if __name__ == '__main__':
    unittest.main()
