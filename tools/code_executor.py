import subprocess
import tempfile
import os
from core.tool import BaseTool

class CodeExecutorTool(BaseTool):
    def __init__(self):
        super().__init__(
            name="code_executor",
            description="Ejecuta codigo Python de forma segura. Uso: code_executor <codigo>"
        )

    def execute(self, code: str) -> str:
        try:
            resultado = subprocess.run(
                ["python3", "-c", code],
                capture_output=True, text=True, timeout=30
            )
            if resultado.returncode == 0:
                return resultado.stdout
            else:
                return f"Error: {resultado.stderr}"
        except subprocess.TimeoutExpired:
            return "Error: Codigo excedio el tiempo limite (30s)"
        except Exception as e:
            return f"Error: {e}"
