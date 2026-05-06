import json
from core.agent import BaseAgent

class PlannerAgent(BaseAgent):
    def __init__(self, llm, model, tools=None):
        self.tools = tools or {}
        tool_names = list(self.tools.keys()) if hasattr(self.tools, 'keys') else []
        prompt = (
            'Eres planificador. Descompone en pasos atomicos.\n\n'
            'Herramientas: ' + ', '.join(tool_names) + '\n'
            '- datos reales: web_search + web_reader\n'
            '- calcular: calculator\n'
            '- ultimo paso: tool=null\n\n'
            'JSON: {"steps":[{"description":"...","model":"qwen2.5:3b","tool":"nombre o null","tool_input":"input o null"}]}\n'
            'Solo JSON.'
        )
        super().__init__(llm, model, prompt)

    def create_plan(self, task_description):
        self.clear_history()
        resp = self.llm.chat(self.model, [{'role': 'user', 'content': task_description}], system=self.system_prompt, temperature=0.1, max_tokens=300)
        try:
            s = resp.find('{')
            e = resp.rfind('}') + 1
            if s >= 0 and e > s:
                r = json.loads(resp[s:e])
                steps = r.get('steps', [])
                if isinstance(steps, list) and len(steps) > 0:
                    return r
        except:
            pass
        return {'steps': [{'description': task_description, 'model': 'qwen2.5:3b', 'tool': None, 'tool_input': None}]}
