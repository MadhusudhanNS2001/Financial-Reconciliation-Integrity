from src.runtime import load


class PromptRegistry:
    def __init__(self, definitions):
        self.definitions = definitions

    def get(self, stage, route, version=None):
        record = self.definitions[stage][route]
        selected = version or record['active']
        return load(record['versions'][selected]), selected
