import json
import time
from rich.console import Console
from core.llm import OllamaClient
from agents.supervisor import SupervisorAgent
from agents.planner import PlannerAgent
from agents.executor import ExecutorAgent
from agents.learner import LearnerAgent
from agents.presenter import PresenterAgent
from tools.web_search import WebSearchTool, WebReaderTool
from tools.code_executor import CodeExecutorTool
from tools.file_ops import FileReadTool, FileWriteTool, ListFilesTool
from tools.calculator import CalculatorTool
from config import MODELS, FALLBACK_MODEL, MAX_LEARNER_RETRIES, MAX_FEEDBACK_RETRIES

console = Console()

class DreamTeamOrchestrator:
    def __init__(self):
        self.llm = OllamaClient()
        self.models = {}
        for role, model in MODELS.items():
            self.models[role] = self.llm.get_best_model(model)
        self.tools = {
            t.name: t for t in [
                WebSearchTool(), WebReaderTool(), CodeExecutorTool(),
                FileReadTool(), FileWriteTool(), ListFilesTool(), CalculatorTool()
            ]
        }
        self.supervisor = SupervisorAgent(self.llm, self.models["supervisor"], self.tools)
        self.planner = PlannerAgent(self.llm, self.models["planner"], self.tools)
        self.models["executor_code"] = self.llm.get_best_model(MODELS.get("executor_code", MODELS["executor"]))
        self.executor = ExecutorAgent(self.llm, self.models["executor"], self.tools)
        self.learner = LearnerAgent(self.llm, self.models["learner"])
        self.presenter = PresenterAgent(self.llm, self.models["presenter"])

    def _safe(self, data):
        if isinstance(data, dict):
            return data.get("result", str(data))
        return str(data)

    def run(self, query: str) -> str:
        start = time.time()
        console.print(f"\n[bold cyan]SISTEMA:[/] Peticion: '{query}'")
        try:
            console.print("[bold yellow]Supervisor:[/] Analizando...")
            analysis = self.supervisor.analyze(query)
            console.print(f"[bold yellow]DEBUG:[/] analysis type = {type(analysis).__name__}: {str(analysis)[:100]}")
            task_type = analysis["task_type"] if isinstance(analysis, dict) else "simple"
            description = analysis["description"] if isinstance(analysis, dict) else query
            console.print(f"[bold green]Supervisor:[/] Tarea: {task_type}")

            if task_type == "simple":
                resultado = self._fast(query, description)
            else:
                resultado = self._complex(query, description)
        except Exception as e:
            resultado = f"Error en orchestrator: {e}"
            console.print(f"[bold red]ERROR:[/] {e}")

        elapsed = time.time() - start
        console.print(f"[dim]--- {elapsed:.1f}s[/dim]")
        return resultado

    def _fast(self, query, description):
        try:
            # Dynamic model selection
            low = (description + " " + query).lower()
            is_code_math = any(w in low for w in ['codigo','code','python','script','programa','funcion','calcula','cuanto es','fibonacci','raiz','+','-','*','/','factorial'])
            if is_code_math:
                self.executor.model = self.models.get("executor_code", self.models["executor"])
            else:
                self.executor.model = self.models["executor"]
            console.print(f"[bold blue]Ejecutor:[/] Tarea directa... (modelo: {self.executor.model.split(':')[0]})")
            step_result = self.executor.execute_simple(description)
            console.print(f"[bold yellow]DEBUG:[/] executor type = {type(step_result).__name__}: {str(step_result)[:100]}")
            exec_text = self._safe(step_result)
            console.print(f"[bold yellow]DEBUG:[/] exec_text = {str(exec_text)[:100]}")

            console.print("[bold magenta]Presenter:[/] Formateando...")
            final = self.presenter.present_simple(exec_text, description)
            console.print(f"[bold yellow]DEBUG:[/] presenter type = {type(final).__name__}")

            console.print("[bold green]SISTEMA:[/] Completado (modo rapido)!\n")
            return final
        except Exception as e:
            console.print(f"[bold red]ERROR en _fast:[/] {e}")
            return f"Error: {e}"

    def _complex(self, query, description):
        total_retries = 0
        try:
            console.print("[bold yellow]Planner:[/] Creando plan...")
            plan = self.planner.create_plan(description)
            steps = plan.get("steps", []) if isinstance(plan, dict) else []
            console.print(f"[bold green]Planner:[/] {len(steps)} pasos")

            results = []
            for i, step in enumerate(steps):
                step_desc = step.get("description", "") if isinstance(step, dict) else str(step)
                step_tools = step.get("tools", []) if isinstance(step, dict) else []
                console.print(f"[bold blue]Ejecutor:[/] Paso {i+1}/{len(steps)}...")
                step_result = self.executor.execute_step(step_desc, step_tools)
                step_text = self._safe(step_result)

                for attempt in range(MAX_LEARNER_RETRIES + 1):
                    console.print("[bold red]Learner:[/] Evaluando...")
                    evaluation = self.learner.evaluate_step(step_desc, step_text, "")
                    quality = evaluation.get("quality_score", 7) if isinstance(evaluation, dict) else 7
                    console.print(f"[bold red]Learner:[/] Calidad: {quality}/10")
                    if quality >= 7 or attempt >= MAX_LEARNER_RETRIES:
                        break
                    feedback = evaluation.get("feedback", "Mejora") if isinstance(evaluation, dict) else "Mejora"
                    step_result = self.executor.execute_with_feedback(step_desc, feedback)
                    step_text = self._safe(step_result)
                    total_retries += 1
                results.append(step_text)

            all_results = "\n".join([f"Paso {i+1}: {r}" for i, r in enumerate(results)])
            console.print("[bold magenta]Presenter:[/] Formateando...")
            final = self.presenter.present(all_results, description)
            console.print("[bold green]SISTEMA:[/] Completado!\n")
            return final
        except Exception as e:
            console.print(f"[bold red]ERROR en _complex:[/] {e}")
            return f"Error: {e}"
