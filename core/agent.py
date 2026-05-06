from core.llm import OllamaClient

class BaseAgent:
    def __init__(self, llm: OllamaClient, model: str, system_prompt: str):
        self.llm = llm
        self.model = model
        self.system_prompt = system_prompt
        self.history = []

    def think(self, user_msg: str, temperature: float = 0.7) -> str:
        self.history.append({"role": "user", "content": user_msg})
        response = self.llm.chat(self.model, self.history, system=self.system_prompt, temperature=temperature)
        self.history.append({"role": "assistant", "content": response})
        return response

    def clear_history(self):
        self.history = []
