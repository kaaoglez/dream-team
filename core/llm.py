import requests
import json
from config import OLLAMA_BASE_URL, MODELS, FALLBACK_MODEL

class OllamaClient:
    def __init__(self, ollama_url=None):
        self.base_url = ollama_url or OLLAMA_BASE_URL

    def list_models(self):
        try:
            r = requests.get(f"{self.base_url}/api/tags", timeout=5)
            if r.status_code == 200:
                return [m["name"] for m in r.json().get("models", [])]
        except Exception:
            pass
        return []

    def is_available(self):
        try:
            r = requests.get(f"{self.base_url}/api/tags", timeout=5)
            return r.status_code == 200
        except Exception:
            return False

    def get_best_model(self, preferred_model):
        models = self.list_models()
        if not models:
            return FALLBACK_MODEL
        if preferred_model in models:
            return preferred_model
        for m in models:
            if preferred_model.split(":")[0] in m:
                return m
        return models[0]

    def chat(self, model, messages, system=None, temperature=0.7, max_tokens=2048):
        if system:
            messages = [{"role": "system", "content": system}] + messages
        try:
            r = requests.post(
                f"{self.base_url}/api/chat",
                json={"model": model, "messages": messages, "stream": False,
                       "options": {"temperature": temperature, "num_predict": max_tokens}},
                timeout=600
            )
            if r.status_code == 200:
                data = r.json()
                if isinstance(data, dict):
                    msg = data.get("message")
                    if isinstance(msg, dict):
                        content = msg.get("content", "")
                        return content if content else str(data)
                    elif isinstance(msg, str):
                        return msg
                return str(data)
            return f"Error HTTP {r.status_code}"
        except requests.exceptions.Timeout:
            return "Error: Tiempo de espera agotado"
        except Exception as e:
            return f"Error: {str(e)}"

    def check_connection(self):
        try:
            r = requests.get(f"{self.base_url}/api/tags", timeout=5)
            if r.status_code == 200:
                models = [m["name"] for m in r.json().get("models", [])]
                return True, models
            return False, []
        except Exception:
            return False, []
