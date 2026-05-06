import sys, time
sys.path.insert(0, sys.path[0])
from core.llm import OllamaClient
from tools.web_search import WebSearchTool
from agents.planner import PlannerAgent

llm = OllamaClient()
tools = {"web_search": WebSearchTool()}
p = PlannerAgent(llm, "qwen2.5:3b", tools)

t0 = time.time()
plan = p.create_plan("Crea una tabla CSV con los 10 paises mas poblados")
print(f"Time: {time.time()-t0:.1f}s")
print(f"Steps: {len(plan.get('steps', []))}")
