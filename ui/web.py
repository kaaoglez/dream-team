from flask import Flask, render_template, request, jsonify
import json
import sys
import os
import time
import re
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

app = Flask(__name__, template_folder='templates', static_folder='static')

class LogCapture:
    def __init__(self):
        self.logs = []
    def log(self, agent, text, status="", model=""):
        self.logs.append({"agent": agent, "text": text, "status": status, "model": model, "ts": round(time.time(), 2)})

def enrich_search_query(query):
    """Inject year into temporal search queries."""
    now = datetime.now()
    year = now.year
    month = now.month
    if re.search(r'\b(20\d{2})\b', query):
        return query
    # Patrones temporales generales
    temporal_general = [
        r'noticia|news|ultim|recient',
        r'precio|costo|value|valor|mercado|bolsa',
        r'eleccion|election|vot|poll',
        r'evento|event|concierto|estreno|lanzamiento',
        r'actual|current|hoy|today|ahora|now',
    ]
    # Patrones deportivos (usan formato temporada)
    sports = r'playoff|play-offs|postemporada|standing|tabla de|posicion|ranking|liga|season|temporada|copa|campeonato|torneo|nba|nfl|nhl|mlb|fifa|champions|serie'
    if re.search(sports, query, re.IGNORECASE):
        # Deportes: usar formato temporada. Ene-Jun = temporada que empezó año anterior
        if month <= 6:
            return f"{query} {year-1}-{str(year)[2:]}"
        else:
            return f"{query} {year}-{str(year+1)[2:]}"
    if any(re.search(p, query, re.IGNORECASE) for p in temporal_general):
        return f"{query} {year}"
    return query

def needs_decision(query):
    """Determine if we need to ask LLM whether to search, or can decide by keywords."""
    low = query.lower()
    # Si explicitamente pide buscar -> no hay duda
    if any(w in low for w in ['busca','buscar','search','find','look up']):
        return False
    # Si tiene patrones temporales fuertes -> buscar seguro
    temporal_strong = [
        r'playoff|standing|ranking|tabla de',
        r'noticia|news|ultim|recient|hoy|today|ahora',
        r'precio|costo|valor|mercado|bolsa',
        r'actual|current',
    ]
    if any(re.search(p, low) for p in temporal_strong):
        return False
    # Patrones que claramente NO necesitan busqueda
    no_search = [
        r'^(que es|que son|que significa|que es un|que es una|what is|what are|define|explic)',
        r'^(como se dice|como se escribe|como se pronuncia|translate)',
        r'^(hola|buenos|hey|saludos|thanks|gracias|bye|adios)',
        r'^(escrib|crea|redact|genera|resume)',
    ]
    if any(re.search(p, low) for p in no_search):
        return False
    # Ambiguo -> preguntar al LLM
    return True

def run_chat(query):
    start = time.time()
    lc = LogCapture()

    from core.llm import OllamaClient
    from tools.web_search import WebSearchTool, WebReaderTool
    from tools.calculator import CalculatorTool
    from config import MODELS

    llm = OllamaClient()
    model = MODELS.get("supervisor", "llama3:8b")
    ws = WebSearchTool()
    wr = WebReaderTool()
    calc = CalculatorTool()

    lc.log("agent", "Pensando...", "", model.split(":")[0])

    low = query.lower()

    # Math rapida
    has_math = any(c.isdigit() for c in query) and any(op in low for op in ['+','-','*','/'])
    if has_math:
        expr = re.sub(r'[^\d+\-*/().%\s]', '', query).strip()
        if expr:
            lc.log("agent", "Calculando...", "", "calc")
            result = calc.execute(expr)
            lc.log("agent", "Completado", "OK", "calc")
            return result, lc.logs, round(time.time() - start, 1)

    # Decidir si buscar
    must_search = any(w in low for w in ['busca','buscar','search','find','look up'])

    if not must_search and needs_decision(query):
        lc.log("agent", "Analizando si necesito buscar...", "", model.split(":")[0])
        decision_prompt = "Tu conocimiento tiene fecha de corte. Para datos actuales, deportes, noticias, precios, estadisticas: DEBES buscar. Preguntas conceptuales (que es, como funciona, explica): NO busques. SOLO JSON: {\"action\":\"search\",\"query\":\"...\"} o {\"action\":\"answer\"}"
        resp = llm.chat(model, [{"role": "user", "content": query}],
            system=decision_prompt, temperature=0.0, max_tokens=80)
        try:
            s, e = resp.find('{'), resp.rfind('}') + 1
            if s >= 0 and e > s:
                d = json.loads(resp[s:e])
                if d.get("action") == "search":
                    must_search = True
                    query = d.get("query", query)
        except:
            pass

    search_data = ""
    if must_search:
        enriched = enrich_search_query(query)
        lc.log("agent", "Buscando: " + enriched[:60], "", "search")
        search_result = ws.execute(enriched)
        lc.log("agent", "Leyendo pagina...", "", "reader")
        urls = re.findall(r'URL:\s*(https?://[^\s]+)', search_result)
        if urls:
            page = wr.execute(urls[0])
            search_data = "DATOS REALES:\n" + search_result + "\n\nPAGINA:\n" + page[:4000]
        else:
            search_data = "DATOS REALES:\n" + search_result

    if search_data:
        lc.log("agent", "Sintesis con datos reales...", "", model.split(":")[0])
        final_prompt = search_data + "\n\nPeticion: " + query + "\n\nINSTRUCCIONES:\n- Responde usando SOLO los datos proporcionados arriba\n- NUNCA respondas con solo una lista de enlaces\n- Extrae los DATOS CONCRETOS: numeros, nombres, fechas, resultados\n- Si es una tabla/clasificacion, reprodela con los datos reales\n- No inventes nada que no esté en los datos"
    else:
        lc.log("agent", "Respondiendo...", "", model.split(":")[0])
        final_prompt = query

    response = llm.chat(model, [{"role": "user", "content": final_prompt}],
        system="Eres un asistente inteligente. Responde en el mismo idioma de la pregunta. Si tienes datos de busqueda, usalos obligatoriamente.", temperature=0.3)

    lc.log("agent", "Completado", "OK", model.split(":")[0])
    return response, lc.logs, round(time.time() - start, 1)

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/status")
def status():
    return jsonify({"status": "ok"})

@app.route("/api/chat", methods=["POST"])
def chat():
    try:
        data = request.json
        query = data.get("query", "")
        if not query:
            return jsonify({"error": "No hay consulta", "result": "", "logs": [], "elapsed": 0})
        result, logs, elapsed = run_chat(query)
        return jsonify({"result": result, "logs": logs, "error": None, "elapsed": elapsed})
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"result": "", "logs": [], "error": str(e), "elapsed": 0})

if __name__ == "__main__":
    print("\n  Dream Team AI v4\n  http://192.168.3.2:5001\n")
    app.run(host="0.0.0.0", port=5001, debug=False)
