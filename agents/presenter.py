from core.agent import BaseAgent

class PresenterAgent(BaseAgent):
    def __init__(self, llm, model):
        prompt = """Formatea en Markdown. Mismo idioma. Breve. No inventes datos."""
        super().__init__(llm, model, prompt)

    def present(self, results, original_task):
        self.clear_history()
        # Si ya tiene formato tabla/CSV, devolver directo
        lines = results.strip().split("\n")
        has_csv = any("," in line for line in lines[:3])
        has_md_table = any("|" in line for line in lines[:3])
        if has_csv or has_md_table:
            return results.strip()

        # Si el resultado ya es largo y bien estructurado, no reformatear
        if len(results) > 500:
            return results.strip()

        # Solo reformatear si es texto corto y desordenado
        short = results[:800] if len(results) > 800 else results
        try:
            return self.llm.chat(self.model, [{"role": "user", "content": "Tarea: " + original_task + "\n\nResultado:\n" + short}],
                                  system=self.system_prompt, temperature=0.3, max_tokens=300)
        except:
            return results.strip()
