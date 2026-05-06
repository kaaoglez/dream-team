import re
from core.agent import BaseAgent

class ExecutorAgent(BaseAgent):
    def __init__(self, llm, model, tools=None):
        prompt = """Eres el Ejecutor del Dream Team AI. Ejecutas la tarea que se te asigna.

Si tienes contexto de pasos anteriores, usalo para completar tu tarea actual.
Si se te indica usar una herramienta, respondes con:
TOOL: nombre_herramienta
QUERY: input_para_la_herramienta

Si no necesitas herramientas, responde directamente con el resultado."""
        super().__init__(llm, model, prompt)
        self.tools = tools or {}

    def execute_atomic(self, description, model=None, tool=None, tool_input=None):
        if model:
            self.model = model
        self.clear_history()

        # Camino mas rapido: herramienta con input directo, sin LLM
        if tool and tool_input and tool in self.tools:
            result = self._use_tool(tool, tool_input)
            return {"result": result, "tool_used": tool, "tool_output": result}

        # Herramienta especificada pero sin input: LLM decide
        if tool:
            response = self.think(f"Tarea: {description}\nUsa la herramienta: {tool}")
            return self._process(description, response)

        # Sin herramienta: razonamiento puro del modelo
        response = self.think(description)
        return {"result": response, "tool_used": None, "tool_output": ""}

    def execute_step(self, description, tool_names=None):
        self.clear_history()
        tools_hint = ""
        if tool_names:
            tools_hint = "\nHerramientas: " + ", ".join(tool_names) + "\nDebes usar estas herramientas."
        response = self.think(description + tools_hint)
        return self._process(description, response)

    def execute_simple(self, description):
        self.clear_history()
        low = description.lower()
        has_math = any(w in low for w in ['cuanto','calcula','suma','resta','multiplica','divide','+','-','*','/','=','resultado','fibonacci','raiz','porcentaje'])
        has_digits = any(c.isdigit() for c in description)
        if has_math and has_digits and 'calculator' in self.tools:
            expr = description
            for word in ['cuanto es','cuanto es el resultado de','calcula','calcula el resultado de','calcula cuantos','resuelve','usa calculator']:
                expr = expr.replace(word, '').strip()
            expr = re.sub(r'[^\d+\-*/().%\s]', '', expr).strip()
            if expr:
                result = self._use_tool("calculator", expr)
                if "Error" not in result:
                    return {"result": result, "tool_used": "calculator", "tool_output": result}
        response = self.think(description)
        return self._process(description, response)

    def execute_with_feedback(self, description, feedback):
        response = self.think("Feedback: " + feedback + "\n\nMejora: " + description)
        return self._process(description, response)

    def _process(self, description, response):
        lines = response.strip().split("\n")
        if lines and lines[0].strip().startswith("TOOL:"):
            tool_name = lines[0].strip().replace("TOOL:", "").strip()
            query = ""
            for line in lines[1:]:
                if line.strip().startswith("QUERY:"):
                    query = line.strip().replace("QUERY:", "").strip()
                    break
            result = self._use_tool(tool_name, query)
            return {"result": result, "tool_used": tool_name, "tool_output": result}
        return {"result": response, "tool_used": None, "tool_output": ""}

    def _use_tool(self, name, query):
        if name in self.tools:
            try:
                result = self.tools[name].execute(query)
                return "Resultado: " + str(result)
            except Exception as e:
                return "Error: " + str(e)
        return "Herramienta no encontrada: " + name
