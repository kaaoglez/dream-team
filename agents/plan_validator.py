import json
from core.agent import BaseAgent

class PlanValidator(BaseAgent):
    def __init__(self, llm, model):
        prompt = """Revisa este plan de tareas. El sistema tiene estas herramientas: web_search, web_reader, calculator, code_executor, file_generator.

Piensa: la tarea necesita datos que no estan en memoria del modelo? (poblacion, precios, noticias, rankings, estadisticas, datos actualizados) Si es asi, el plan DEBE empezar con web_search y luego web_reader.
Piensa: la tarea necesita calculos? Si es asi, debe usar calculator.

Si el plan esta bien, responde: {"valid": true}
Si necesita correccion, responde con el plan corregido: {"steps": [...]}

Cada paso: {"description": "...", "model": "...", "tool": "... o null", "tool_input": "... o null"}
El ultimo paso debe tener tool=null para sintetizar resultados."""
        super().__init__(llm, model, prompt)

    def validate(self, query, steps):
        steps_json = json.dumps(steps, ensure_ascii=False, indent=2)
        msg = "Tarea del usuario: " + query + "\n\nPlan creado:\n" + steps_json
        response = self.llm.chat(self.model, [{"role": "user", "content": msg}],
                                  system=self.system_prompt, temperature=0.1, max_tokens=500)
        try:
            start = response.find('{')
            end = response.rfind('}') + 1
            if start >= 0 and end > start:
                result = json.loads(response[start:end])
                if result.get("valid") == True:
                    return steps, False
                if "steps" in result:
                    return result["steps"], True
        except:
            pass
        return steps, False
