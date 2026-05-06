import json
import re
from core.agent import BaseAgent

class SupervisorAgent(BaseAgent):
    def __init__(self, llm, model, tools=None):
        prompt = """Clasifica la peticion y decide si necesita datos de internet.

JSON con estos campos:
- action: "direct" o "plan"
- needs_search: true si la tarea necesita datos reales/actuales/verificables (poblacion, precios, noticias, rankings, estadisticas, listas de paises, etc), false si no
- description: descripcion breve de la tarea

Si action es "direct":
- tool: "calculator" si es solo matematica, null si no
- tool_input: la expresion si es calculator, null si no
- model: "deepseek-coder" si es calculator, "qwen2.5:3b" si no

Ejemplos:
"Cuantos es 2+2" -> {"action":"direct","needs_search":false,"description":"sumar 2+2","tool":"calculator","tool_input":"2+2","model":"deepseek-coder"}
"10 paises mas poblados" -> {"action":"plan","needs_search":true,"description":"buscar y listar 10 paises mas poblados"}
"explica como funciona un motor" -> {"action":"plan","needs_search":false,"description":"explicar funcionamiento de motor"}

Solo JSON."""
        super().__init__(llm, model, prompt)
        self.tools = tools or {}

    def analyze(self, query):
        self.clear_history()
        low = query.lower()

        # Math directa rapida
        has_digits = any(c.isdigit() for c in query)
        has_ops = any(op in low for op in ['+','-','*','/'])
        if has_digits and has_ops:
            clean = re.sub(r'[^\d+\-*/().%\s]', '', query).strip()
            if clean and any(c.isdigit() for c in clean):
                mixed = ['describ','explic','proceso','paso','demuestra','detalla','como funciona']
                if any(w in low for w in mixed):
                    return {"action": "plan", "needs_search": False, "description": query, "_math_expr": clean}
                return {"action": "direct", "needs_search": False, "description": query,
                        "tool": "calculator", "tool_input": clean, "model": "deepseek-coder"}

        # LLM decide
        response = self.llm.chat(self.model, [{"role": "user", "content": query}],
                                  system=self.system_prompt, temperature=0.1, max_tokens=150)
        try:
            start = response.find('{')
            end = response.rfind('}') + 1
            if start >= 0 and end > start:
                result = json.loads(response[start:end])
                if "action" in result:
                    result.setdefault("needs_search", False)
                    if result.get("tool") == "calculator":
                        ti = result.get("tool_input", query)
                        clean = re.sub(r'[^\d+\-*/().%\s]', '', ti).strip()
                        result["tool_input"] = clean if clean else ti
                    return result
        except:
            pass
        return {"action": "direct", "needs_search": False, "description": query, "tool": None, "tool_input": None}
