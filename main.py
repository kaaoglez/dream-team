import sys
import argparse
from core.orchestrator import DreamTeamOrchestrator
from core.llm import OllamaClient
from rich.console import Console
from rich.panel import Panel

console = Console()

def print_banner():
    console.print("\n[bold cyan]============================================[/]")
    console.print("[bold cyan]     DREAM TEAM AI v1.0[/]")
    console.print("[bold cyan]============================================[/]")
    console.print("[dim]Supervisor -> Planner -> Executor -> Presenter[/]")
    console.print("[dim]             ^ Learner <-> Feedback[/]")
    console.print("[bold cyan]============================================[/]\n")

def main():
    parser = argparse.ArgumentParser(description="Dream Team AI")
    parser.add_argument("--status", action="store_true", help="Ver estado del sistema")
    parser.add_argument("--streamlit", action="store_true", help="Iniciar interfaz web")
    args = parser.parse_args()

    if args.status:
        show_status()
        return

    if args.streamlit:
        import subprocess
        subprocess.run(["streamlit", "run", "ui/app.py"])
        return

    print_banner()

    try:
        orchestrator = DreamTeamOrchestrator()
    except Exception as e:
        console.print(f"[bold red]Error iniciando:[/] {e}")
        return

    console.print("[dim]Escribe tu peticion. Comandos: salir, estado\n[/]")

    while True:
        try:
            query = console.input("[bold green][TU] > [/]")
        except (EOFError, KeyboardInterrupt):
            console.print("\n[dim]Adios![/]")
            break

        query = query.strip()
        if not query:
            continue
        if query.lower() in ("salir", "exit", "quit"):
            console.print("[dim]Adios![/]")
            break
        if query.lower() in ("estado", "status"):
            show_status()
            continue

        try:
            resultado = orchestrator.run(query)
            if resultado:
                console.print(Panel(resultado, title="[bold]RESULTADO[/]", border_style="green"))
        except Exception as e:
            console.print(f"[bold red]Error:[/] {e}")

def show_status():
    llm = OllamaClient()
    console.print("\n[bold]Estado del Sistema[/]\n")

    ok, models = llm.check_connection()
    if ok:
        console.print("[green]  [OK] Ollama conectado[/]")
    else:
        console.print("[red]  [FAIL] Ollama no responde[/]")
        return

    from config import MODELS, FALLBACK_MODEL
    for role, model in MODELS.items():
        best = llm.get_best_model(model)
        icon = "[green]" if best == model else "[yellow]"
        console.print(f"    {icon}{role}: {best}[/]")

    try:
        from tools.web_search import WebSearchTool, WebReaderTool
        from tools.code_executor import CodeExecutorTool
        from tools.file_ops import FileReadTool, FileWriteTool, ListFilesTool
        from tools.calculator import CalculatorTool
        tools = [WebSearchTool(), WebReaderTool(), CodeExecutorTool(),
                 FileReadTool(), FileWriteTool(), ListFilesTool(), CalculatorTool()]
        names = [t.name for t in tools]
        console.print(f"\n  Herramientas: {', '.join(names)}")
    except Exception as e:
        console.print(f"\n  [red]Error cargando herramientas: {e}[/]")
    console.print()

if __name__ == "__main__":
    main()
