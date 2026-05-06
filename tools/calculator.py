import re
from core.tool import BaseTool

class CalculatorTool(BaseTool):
    def __init__(self):
        super().__init__(
            name="calculator",
            description="Calcula expresiones matematicas. Uso: calculator <expresion>"
        )

    def execute(self, expression: str) -> str:
        try:
            expr = expression.replace("x", "*").replace("^", "**")
            expr = re.sub(r'[^0-9+\-*/().%\s]', '', expr)
            if not expr.strip():
                return "Error: Expresion vacia"
            resultado = eval(expr)
            return str(resultado)
        except ZeroDivisionError:
            return "Error: Division por cero"
        except Exception as e:
            return f"Error: {e}"
