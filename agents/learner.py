import json
from core.agent import BaseAgent

class LearnerAgent(BaseAgent):
    def __init__(self, llm, model):
        prompt = """Eres el Learner del Dream Team AI. Evalúas la calidad de los resultados.

Responde SOLO JSON:
{"quality_score": N, "feedback": "que mejorar", "needs_retry": true_o_false}

- quality_score: numero del 1 al 10
- needs_retry: true solo si el resultado es incorrecto o incompleto
- feedback: específico sobre qué falta o qué está mal
- Si el resultado es correcto y completo, quality_score >= 7 y needs_retry=false"""
        super().__init__(llm, model, prompt)

    def evaluate(self, task_description, result):
        self.clear_history()
        response = self.think(f"Tarea: {task_description}\nResultado: {result}")
        try:
            start = response.find('{')
            end = response.rfind('}') + 1
            if start >= 0 and end > start:
                data = json.loads(response[start:end])
                score = data.get("quality_score", 7)
                score = int(score) if isinstance(score, (int, float, str)) and str(score).isdigit() else 7
                needs = data.get("needs_retry", False)
                if isinstance(needs, str):
                    needs = needs.lower() == "true"
                feedback = data.get("feedback", "")
                return {"quality_score": score, "feedback": feedback, "needs_retry": needs}
        except:
            pass
        return {"quality_score": 7, "feedback": "", "needs_retry": False}

    def evaluate_step(self, task_description, result, context):
        return self.evaluate(task_description, result)

    def final_evaluate(self, task_description, results):
        return self.evaluate(task_description, results)
