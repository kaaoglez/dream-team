import csv
import os
from datetime import datetime
from core.tool import BaseTool

class FileGeneratorTool(BaseTool):
    def __init__(self):
        super().__init__(
            name="file_generator",
            description="Genera archivos. Formatos: csv, txt, json. Uso: file_generator tipo|contenido. Ejemplo: file_generator csv|nombre,edad\nJuan,25\nAna,30"
        )

    def execute(self, args: str) -> str:
        try:
            parts = args.split("|", 1)
            file_type = parts[0].strip().lower()
            content = parts[1].strip() if len(parts) > 1 else ""

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"dream_team_output_{timestamp}"
            output_dir = os.path.expanduser("~/dream-team-ai/output")
            os.makedirs(output_dir, exist_ok=True)

            if file_type == "csv":
                filepath = os.path.join(output_dir, filename + ".csv")
                lines = content.strip().split("\n")
                if lines:
                    reader = csv.reader(lines)
                    with open(filepath, "w", newline="") as f:
                        writer = csv.writer(f)
                        writer.writerows(reader)
                    rows = len(lines)
                    return f"Archivo CSV creado: {filepath} ({rows} filas)"

            elif file_type == "txt":
                filepath = os.path.join(output_dir, filename + ".txt")
                with open(filepath, "w") as f:
                    f.write(content)
                chars = len(content)
                return f"Archivo TXT creado: {filepath} ({chars} caracteres)"

            elif file_type == "json":
                import json as j
                filepath = os.path.join(output_dir, filename + ".json")
                j.loads(content)
                with open(filepath, "w") as f:
                    f.write(content)
                return f"Archivo JSON creado: {filepath}"

            else:
                return f"Formato no soportado: {file_type}. Usa: csv, txt o json"

        except Exception as e:
            return f"Error: {e}"

class ListOutputFilesTool(BaseTool):
    def __init__(self):
        super().__init__(
            name="list_outputs",
            description="Lista los archivos generados por Dream Team. Uso: list_outputs"
        )

    def execute(self, query: str) -> str:
        try:
            output_dir = os.path.expanduser("~/dream-team-ai/output")
            os.makedirs(output_dir, exist_ok=True)
            files = os.listdir(output_dir)
            if not files:
                return "No hay archivos generados."
            result = []
            for f in sorted(files, reverse=True):
                path = os.path.join(output_dir, f)
                size = os.path.getsize(path)
                mtime = datetime.fromtimestamp(os.path.getmtime(path)).strftime("%Y-%m-%d %H:%M")
                result.append(f"- {f} ({size} bytes, {mtime})")
            return "\n".join(result)
        except Exception as e:
            return f"Error: {e}"