from abc import ABC, abstractmethod

class BaseTool(ABC):
    def __init__(self, name="unnamed", description="No description"):
        self.name = name
        self.description = description

    @abstractmethod
    def execute(self, query: str) -> str:
        pass

    def format_for_agent(self):
        return f"- {self.name}: {self.description}"
