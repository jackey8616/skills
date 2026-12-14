class CacheClosed(RuntimeError):
    pass


class SingleFlightCache:
    def __init__(self, ttl, clock):
        self.ttl = ttl
        self.clock = clock
        self.values = {}
        self.closed = False

    async def get(self, key, factory):
        if self.closed:
            raise CacheClosed('cache closed')
        found = self.values.get(key)
        if found is not None and self.clock() < found[0]:
            return found[1]
        value = await factory()
        if self.ttl:
            self.values[key] = (self.clock() + self.ttl, value)
        return value

    def invalidate(self, key):
        self.values.pop(key, None)

    async def aclose(self):
        self.closed = True
        self.values.clear()
