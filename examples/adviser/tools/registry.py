"""The part of the Hermes tool registry that the kit uses, for the offline stand-in."""


class Registry:
    def __init__(self):
        self.known = {}

    def register(self, *, name, toolset, schema, handler):
        self.known[name] = dict(toolset=toolset, schema=schema, handler=handler)

    def named(self, toolsets):
        return {k: v for k, v in self.known.items() if v["toolset"] in toolsets}


registry = Registry()
