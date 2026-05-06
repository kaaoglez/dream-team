import os
from core.tool import BaseTool

class FileReadTool(BaseTool):
    def __init__(self):
        super().__init__(
            name="file_read",
            description="Lee un archivo de texto. Uso: file_read <ruta>"
        )

    def execute(self, filepath: str) -> str:
        try:
            with open(filepath, "r") as f:
                return f.read()[:5000]
        except FileNotFoundError:
            return f"Error: Archivo no encontrado: {filepath}"
        except Exception as e:
            return f"Error: {e}"

class FileWriteTool(BaseTool):
    def __init__(self):
        super().__init__(
            name="file_write",
            description="Escribe contenido en un archivo. Uso: file_write <ruta>|<contenido>"
        )

    def execute(self, args: str) -> str:
        try:
            parts = args.split("|", 1)
            filepath = parts[0].strip()
            content = parts[1].strip() if len(parts) > 1 else ""
            with open(filepath, "w") as f:
                f.write(content)
            return f"OK: Escrito en {filepath}"
        except Exception as e:
            return f"Error: {e}"

class ListFilesTool(BaseTool):
    def __init__(self):
        super().__init__(
            name="list_files",
            description="Lista archivos en un directorio. Uso: list_files <ruta>"
        )

    def execute(self, path: str) -> str:
        try:
            items = os.listdir(path)
            return "\n".join(items) if items else "Directorio vacio"
        except Exception as e:
            return f"Error: {e}"
