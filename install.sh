#!/bin/bash
set -e
echo "Creando Dream Team AI..."
mkdir -p core agents tools ui logs

cat > requirements.txt << 'EOF'
requests>=2.31.0
duckduckgo-search>=6.0.0
streamlit>=1.35.0
rich>=13.7.0
beautifulsoup4>=4.12.0
EOF

cat > config.py << 'EOF'
OLLAMA_BASE_URL = "http://127.0.0.1:11434"
MODELS = {
    "supervisor": "qwen2.5:latest",
    "planner": "deepseek-r1:latest",
    "executor": "qwen2.5:latest",
    "learner": "deepseek-r1:latest",
    "presenter": "qwen2.5:latest",
}
FALLBACK_MODEL = "qwen2.5:latest"
MAX_LEARNER_RETRIES = 2
MAX_FEEDBACK_RETRIES = 1
LLM_TEMPERATURE = 0.7
LLM_TIMEOUT = 120
CODE_EXECUTION_TIMEOUT = 30
MAX_SEARCH_RESULTS = 5
EOF

touch core/__init__.py agents/__init__.py tools/__init__.py

cat > core/llm.py << 'EOF'
import requests
from typing import Optional
from config import OLLAMA_BASE_URL, LLM_TIMEOUT

class OllamaClient:
    def __init__(self, base_url=OLLAMA_BASE_URL):
        self.base_url = base_url.rstrip("/")
        self._models = None

    def list_models(self):
        if self._models is not None: return self._models
        try:
            r = requests.get(f"{self.base_url}/api/tags", timeout=10)
            if r.ok:
                self._models = [m["name"] for m in r.json().get("models",[])]
                return self._models
        except: pass
        return []

    def is_available(self, model):
        base = model.split(":")[0]
        return any(m==model or m.split(":")[0]==base for m in self.list_models())

    def get_best_model(self, pref, fallback="qwen2.5:latest"):
        if self.is_available(pref): return pref
        if self.is_available(fallback): return fallback
        a = self.list_models()
        if a: return a[0]
        raise RuntimeError(f"No hay modelos. Ollama debe estar en {self.base_url}")

    def chat(self, model, messages, system="", temperature=0.7):
        p = {"model":model,"messages":messages,"stream":False,"options":{"temperature":temperature}}
        if system: p["system"] = system
        try:
            r = requests.post(f"{self.base_url}/api/chat",json=p,timeout=LLM_TIMEOUT)
            r.raise_for_status()
            return r.json().get("message",{}).get("content","")
        except requests.exceptions.Timeout:
            return "Error: Respuesta tarda demasiado."
        except requests.exceptions.ConnectionError:
            return f"Error: No se conecto a Ollama en {self.base_url}"
        except Exception as e:
            return f"Error: {e}"

    def check_connection(self):
        try:
            return requests.get(f"{self.base_url}/api/tags",timeout=5).ok
        except: return False
EOF

cat > core/tool.py << 'EOF'
from abc import ABC, abstractmethod
from typing import Any
class BaseTool(ABC):
    @property
    @abstractmethod
    def name(self) -> str: ...
    @property
    @abstractmethod
    def description(self) -> str: ...
    @abstractmethod
    def execute(self, **kwargs: Any) -> str: ...
    def format_for_agent(self): return f"- **{self.name}**: {self.description}"
EOF

cat > core/agent.py << 'EOF'
from typing import Optional
from core.llm import OllamaClient
from core.tool import BaseTool
class BaseAgent:
    def __init__(self, name, role, goal, backstory, llm_client, model, tools=None):
        self.name=name; self.role=role; self.goal=goal; self.backstory=backstory
        self.llm=llm_client; self.model=model; self.tools=tools or []; self._history=[]
    @property
    def system_prompt(self):
        ts = ""
        if self.tools:
            tl = "\n".join(t.format_for_agent() for t in self.tools)
            ts = f"\nHERRAMIENTAS:\n{tl}\n\nUsa: HERRAMIENTA: nombre / PARAMETROS: k=v"
        return f"Eres {self.name}, {self.role} del Dream Team AI.\nOBJETIVO: {self.goal}\nCONTEXTO: {self.backstory}{ts}\n\nREGLAS:\n- Responde en español.\n- Se conciso pero completo."
    def think(self, msg, temp=0.7):
        self._history.append({"role":"user","content":msg})
        r = self.llm.chat(model=self.model,messages=self._history,system=self.system_prompt,temperature=temp)
        self._history.append({"role":"assistant","content":r})
        return r
    def clear_history(self): self._history=[]
EOF

cat > agents/supervisor.py << 'EOF'
import json
from core.agent import BaseAgent
class SupervisorAgent(BaseAgent):
    def __init__(self, llm, model):
        super().__init__("Supervisor","Supervisor del equipo","Analizar peticiones y decidir estrategia",
            "Eres el lider del Dream Team AI.",llm,model)
    def analyze(self, user_input):
        r = self.think(f'''Analiza esta peticion:
PETICION: "{user_input}"
Responde EXACTAMENTE en JSON:
{{"task_type":"simple o complex","description":"descripcion clara","suggested_tools":["tools"],"complexity":"por que"}}
Herramientas: web_search, web_reader, code_executor, file_read, file_write, list_files, calculator
"simple": busqueda/calculo/pregunta directa. "complex": multiples pasos/combinar herramientas.''', temp=0.3)
        try:
            j = json.loads(r[r.find("{"):r.rfind("}")+1])
            return {"task_type":j.get("task_type","simple"),"description":j.get("description",user_input),
                    "suggested_tools":j.get("suggested_tools",[]),"complexity":j.get("complexity","")}
        except:
            return {"task_type":"complex","description":user_input,"suggested_tools":[],"complexity":""}
EOF

cat > agents/planner.py << 'EOF'
import json
from core.agent import BaseAgent
class PlannerAgent(BaseAgent):
    def __init__(self, llm, model):
        super().__init__("Planner","Planificador","Crear planes detallados","Eres el estratega del Dream Team AI.",llm,model)
    def create_plan(self, user_input, analysis, tools):
        r = self.think(f'''Crea plan para: {analysis.get("description",user_input)}
Herramientas: {", ".join(tools)}
Responde JSON: {{"strategy":"descripcion","steps":[{{"id":1,"action":"que hacer","tool":"herramienta o null","tool_params":{{}},"expected_output":"resultado","depends_on":[]}}]}}
Maximo 8 pasos.''', temp=0.4)
        try:
            j = json.loads(r[r.find("{"):r.rfind("}")+1])
            steps = j.get("steps",[])
            for i,s in enumerate(steps): s.setdefault("id",i+1); s.setdefault("action",""); s.setdefault("tool",None); s.setdefault("tool_params",None); s.setdefault("expected_output",""); s.setdefault("depends_on",[])
            return {"strategy":j.get("strategy",""),"steps":steps}
        except:
            return {"strategy":"directa","steps":[{"id":1,"action":analysis.get("description",user_input),"tool":None,"tool_params":None,"expected_output":"resolver","depends_on":[]}]}
    def revise_plan(self, plan, fb, results):
        done = "\n".join(f"- Paso {r['id']}: {'OK' if r.get('success') else 'FALLO'}" for r in results)
        r = self.think(f'''Revisa plan: {plan.get("strategy","")}
Ejecutados: {done}. Problema: {fb.get("plan_issue","Ninguno")}. Sugerencia: {fb.get("plan_suggestion","")}
Si bien responde: {{"strategy":"mantener","steps":[]}}''', temp=0.4)
        try:
            j = json.loads(r[r.find("{"):r.rfind("}")+1])
            if j.get("strategy")=="mantener" or not j.get("steps"): return {"strategy":"mantener","steps":[]}
            for i,s in enumerate(j["steps"]): s["id"]=i+1
            return j
        except: return {"strategy":"mantener","steps":[]}
EOF

cat > agents/executor.py << 'EOF'
from core.agent import BaseAgent
from core.tool import BaseTool
class ExecutorAgent(BaseAgent):
    def __init__(self, llm, model, tools):
        super().__init__("Ejecutor","Ejecutor","Ejecutar pasos del plan","Eres el trabajador del Dream Team AI.",llm,model,tools)
    def execute_step(self, step, context=""):
        action=step.get("action",""); tn=step.get("tool"); tp=step.get("tool_params") or {}
        ctx = f"\nCONTEXTO:\n{context}" if context else ""
        tool = next((t for t in self.tools if t.name==tn), None)
        first=""
        if tool:
            try: return {"success":True,"result":tool.execute(**tp),"tool_used":tn,"action":action}
            except Exception as e: first=f"Error: {e}\n"
        tl="\n".join(t.format_for_agent() for t in self.tools)
        resp = self.think(f"Ejecuta paso:\nACCION: {action}\n{f'HERRAMIENTA: {tn}' if tn else 'Elige herramienta'}\n{ctx}{first}\nHERRAMIENTAS:\n{tl}", temp=0.3)
        tr = self._extract(resp)
        return {"success":True,"result":tr or resp,"tool_used":tn or ("auto" if tr else "llm"),"action":action}
    def execute_simple(self, user_input):
        tl="\n".join(t.format_for_agent() for t in self.tools)
        resp = self.think(f'Resuelve: "{user_input}"\nHERRAMIENTAS:\n{tl}', temp=0.5)
        tr = self._extract(resp)
        return {"success":True,"result":tr or resp,"tool_used":"auto" if tr else "llm","action":user_input}
    def execute_with_feedback(self, step, context, fb):
        tl="\n".join(t.format_for_agent() for t in self.tools)
        resp = self.think(f'Re-ejecuta paso: {step.get("action","")}\nCONTEXTO: {context}\nMal: {fb.get("what_wrong","")}\nMejora: {fb.get("improvement","")}\nHERRAMIENTAS:\n{tl}', temp=0.4)
        tr = self._extract(resp)
        return {"success":True,"result":tr or resp,"tool_used":"auto","action":f"[Retry] {step.get('action','')}"}
    def _extract(self, resp):
        tn=None; params={}
        for line in resp.strip().split("\n"):
            l=line.strip()
            if l.upper().startswith("HERRAMIENTA:"): tn=l.split(":",1)[1].strip().lower()
            elif l.upper().startswith("PARAMETROS:"):
                for p in l.split(":",1)[1].strip().split(","):
                    if "=" in p:
                        k,v=p.strip().split("=",1); params[k.strip()]=v.strip().strip("'\"")
        if not tn: return None
        for t in self.tools:
            if t.name==tn:
                try: return f"[{tn}]:\n{t.execute(**params)}"
                except Exception as e: return f"[Error {tn}]: {e}"
        return None
EOF

cat > agents/learner.py << 'EOF'
import json
from core.agent import BaseAgent
class LearnerAgent(BaseAgent):
    def __init__(self, llm, model):
        super().__init__("Learner","Evaluador","Evaluar calidad y dar retroalimentacion","Eres el cerebro critico del Dream Team AI.",llm,model)
    def evaluate_step(self, step, result, context=""):
        r = self.think(f'Evalua resultado:\nPASO: {step.get("action","")}\nHERRAMIENTA: {result.get("tool_used","")}\nRESULTADO: {result.get("result","")[:1000]}\n{f"CONTEXTO: {context[:500]}" if context else ""}\n\nResponde JSON: {{"is_good":bool,"what_wrong":"","improvement":"","suggestion":"","plan_issue":"","plan_suggestion":"","plan_correct":bool,"needs_retry":bool}}', temp=0.3)
        try:
            j=json.loads(r[r.find("{"):r.rfind("}")+1])
            return {k:j.get(k,True if k=="is_good" else (True if k=="plan_correct" else "")) for k in ["is_good","what_wrong","improvement","suggestion","plan_issue","plan_suggestion","plan_correct","needs_retry"]}
        except: return {"is_good":True,"what_wrong":"","improvement":"","suggestion":"","plan_issue":"","plan_suggestion":"","plan_correct":True,"needs_retry":False}
    def final_evaluate(self, user_input, results):
        s="\n".join(f"Paso {r.get('id','?')}: {r.get('action','')}\nResultado: {str(r.get('result',''))[:300]}" for r in results)
        r = self.think(f'Evalua resultado FINAL:\nPETICION: "{user_input}"\nRESULTADOS:\n{s}\n\nResponde JSON: {{"is_complete":bool,"quality_score":1-10,"issues":"","suggestion":"","needs_retry":bool}}', temp=0.2)
        try:
            j=json.loads(r[r.find("{"):r.rfind("}")+1])
            return {"is_complete":j.get("is_complete",True),"quality_score":j.get("quality_score",8),"issues":j.get("issues",""),"suggestion":j.get("suggestion",""),"needs_retry":j.get("needs_retry",False)}
        except: return {"is_complete":True,"quality_score":8,"issues":"","suggestion":"","needs_retry":False}
EOF

cat > agents/presenter.py << 'EOF'
from core.agent import BaseAgent
class PresenterAgent(BaseAgent):
    def __init__(self, llm, model):
        super().__init__("Presenter","Presentador","Presentar resultados claros","Eres el comunicador del Dream Team AI. Usas Markdown.",llm,model)
    def present(self, user_input, results, quality=0):
        rt="\n\n".join(f"Paso {r.get('id','?')}: {r.get('action','')}\nResultado:\n```\n{str(r.get('result',''))[:2000]}\n```" for r in results)
        return self.think(f'Presenta profesionalmente:\nPETICION: "{user_input}"\nCALIDAD: {quality or "N/A"}\nRESULTADOS:\n{rt}\n\n1. Resumen claro al inicio\n2. Markdown: **negritas**, listas, encabezados\n3. NO menciones agentes/herramientas\n4. Espanol', temp=0.6)
    def present_simple(self, user_input, result):
        return self.think(f'Presenta: "{user_input}"\nRESULTADO: {result[:3000]}\n\nRespuesta directa. Markdown. NO menciones herramientas. Espanol.', temp=0.6)
EOF

cat > tools/calculator.py << 'EOF'
import math, re
from typing import Any
from core.tool import BaseTool
class CalculatorTool(BaseTool):
    @property
    def name(self): return "calculator"
    @property
    def description(self): return "Calculos matematicos: aritmetica, trigonometria, logaritmos, raices, factoriales."
    def execute(self, **kw):
        expr=kw.get("expression",kw.get("expr",""))
        if not expr: return "Error: requiere 'expression'."
        try:
            e=expr.strip()
            for o,n in {"√":"sqrt","raiz":"sqrt","sen":"sin","seno":"sin","coseno":"cos","tangente":"tan","ln":"log","PI":"pi","π":"pi","^":"**","×":"*","÷":"/"}.items(): e=e.replace(o,n)
            e=re.sub(r"(\d+)!",r"factorial(\1)",e)
            for w in ["import","os.","sys.","open","__","exec","eval"]: 
                if w in e: return f"Error: no permitido '{w}'"
            sd={"sqrt":math.sqrt,"pow":math.pow,"abs":abs,"round":round,"sin":math.sin,"cos":math.cos,"tan":math.tan,"log":math.log,"log10":math.log10,"exp":math.exp,"pi":math.pi,"e":math.e,"ceil":math.ceil,"floor":math.floor,"factorial":math.factorial,"gcd":math.gcd,"max":max,"min":min,"sum":sum}
            res=eval(e,{"__builtins__":{}},sd)
            if isinstance(res,float): res=int(res) if res==int(res) else round(res,8)
            return f"Calculo: {expr}\nResultado: {res}"
        except ZeroDivisionError: return "Error: division por cero"
        except Exception as e: return f"Error: {e}"
EOF

cat > tools/code_executor.py << 'EOF'
import io, traceback
from contextlib import redirect_stdout, redirect_stderr
from typing import Any
from core.tool import BaseTool
class CodeExecutorTool(BaseTool):
    @property
    def name(self): return "code_executor"
    @property
    def description(self): return "Ejecuta codigo Python. Util para calculos, datos, texto."
    def execute(self, **kw):
        code=kw.get("code","")
        if not code: return "Error: requiere 'code'."
        for d in ["os.system","subprocess","shutil.rmtree","__import__"]:
            if d in code: return f"Error: no permitido '{d}'"
        out=io.StringIO(); err=io.StringIO()
        try:
            sg={"__builtins__":{"print":print,"range":range,"len":len,"int":int,"float":float,"str":str,"list":list,"dict":dict,"tuple":tuple,"set":set,"sorted":sorted,"sum":sum,"max":max,"min":min,"abs":abs,"round":round,"enumerate":enumerate,"zip":zip,"map":map,"True":True,"False":False,"None":None,"ValueError":ValueError,"TypeError":TypeError,"KeyError":KeyError,"IndexError":IndexError},"math":__import__("math"),"json":__import__("json"),"re":__import__("re"),"datetime":__import__("datetime"),"collections":__import__("collections")}
            with redirect_stdout(out),redirect_stderr(err): exec(code,sg,{})
            parts=[]
            if out.getvalue(): parts.append(f"Salida:\n{out.getvalue()}")
            if err.getvalue(): parts.append(f"Errores:\n{err.getvalue()}")
            return "\n".join(parts) if parts else "Sin salida."
        except Exception as e: return f"Error:\n{traceback.format_exc()}"
EOF

cat > tools/file_ops.py << 'EOF'
import os
from typing import Any
from core.tool import BaseTool
class FileReadTool(BaseTool):
    @property
    def name(self): return "file_read"
    @property
    def description(self): return "Lee contenido de un archivo local."
    def execute(self,**kw):
        p=kw.get("path",kw.get("filepath",""))
        if not p: return "Error: requiere 'path'."
        p=os.path.abspath(p)
        try:
            if not os.path.exists(p): return f"No existe: {p}"
            if os.path.getsize(p)>500000: return f"Demasiado grande: {p}"
            with open(p,"r",encoding="utf-8",errors="replace") as f: return f.read()
        except Exception as e: return f"Error: {e}"
class FileWriteTool(BaseTool):
    @property
    def name(self): return "file_write"
    @property
    def description(self): return "Escribe contenido en un archivo."
    def execute(self,**kw):
        p,c=kw.get("path",kw.get("filepath","")),kw.get("content","")
        if not p: return "Error: requiere 'path'."
        if not c: return "Error: requiere 'content'."
        p=os.path.abspath(p)
        try:
            os.makedirs(os.path.dirname(p) or ".",exist_ok=True)
            with open(p,"w",encoding="utf-8") as f: f.write(c)
            return f"Escrito: {p}"
        except Exception as e: return f"Error: {e}"
class ListFilesTool(BaseTool):
    @property
    def name(self): return "list_files"
    @property
    def description(self): return "Lista archivos en un directorio."
    def execute(self,**kw):
        dp=os.path.abspath(kw.get("path",kw.get("dirpath",".")))
        try:
            if not os.path.isdir(dp): return f"No es directorio: {dp}"
            entries=sorted(os.listdir(dp))
            if not entries: return f"Vacio: {dp}"
            return f"Contenido de {dp}:\n"+"\n".join(("📁 "+e+"/" if os.path.isdir(os.path.join(dp,e)) else "📄 "+e) for e in entries)
        except Exception as e: return f"Error: {e}"
EOF

cat > tools/web_search.py << 'EOF'
from typing import Any
from core.tool import BaseTool
from config import MAX_SEARCH_RESULTS
class WebSearchTool(BaseTool):
    @property
    def name(self): return "web_search"
    @property
    def description(self): return "Busca en internet con DuckDuckGo. Gratis, sin API."
    def execute(self,**kw):
        q=kw.get("query","")
        if not q: return "Error: requiere 'query'."
        try:
            from duckduckgo_search import DDGS
            results=[]
            with DDGS() as ddgs:
                for r in ddgs.text(q,max_results=MAX_SEARCH_RESULTS):
                    results.append(f"**{r.get('title','')}**\n{r.get('href','')}\n{r.get('body','')}\n")
            return f"Resultados '{q}':\n\n" + ("---\n".join(results) if results else "Sin resultados")
        except ImportError: return "Error: pip install duckduckgo-search"
        except Exception as e: return f"Error: {e}"
class WebReaderTool(BaseTool):
    @property
    def name(self): return "web_reader"
    @property
    def description(self): return "Lee contenido de una pagina web."
    def execute(self,**kw):
        url=kw.get("url","")
        if not url: return "Error: requiere 'url'."
        if not url.startswith(("http://","https://")): url="https://"+url
        try:
            import requests
            from bs4 import BeautifulSoup
            r=requests.get(url,headers={"User-Agent":"Mozilla/5.0"},timeout=15)
            r.raise_for_status()
            soup=BeautifulSoup(r.text,"html.parser")
            for t in soup(["script","style","nav","footer","header"]): t.decompose()
            text=soup.get_text(separator="\n",strip=True)
            return f"Contenido de {url}:\n\n{text[:8000]}"
        except ImportError: return "Error: pip install beautifulsoup4"
        except Exception as e: return f"Error: {e}"
EOF

cat > core/orchestrator.py << 'EOF'
import time
from core.llm import OllamaClient
from agents.supervisor import SupervisorAgent
from agents.planner import PlannerAgent
from agents.executor import ExecutorAgent
from agents.learner import LearnerAgent
from agents.presenter import PresenterAgent
from tools.web_search import WebSearchTool,WebReaderTool
from tools.code_executor import CodeExecutorTool
from tools.file_ops import FileReadTool,FileWriteTool,ListFilesTool
from tools.calculator import CalculatorTool
from config import MODELS,FALLBACK_MODEL,MAX_LEARNER_RETRIES,MAX_FEEDBACK_RETRIES

class DreamTeamOrchestrator:
    def __init__(self, ollama_url="http://127.0.0.1:11434", on_log=None):
        self.on_log=on_log or print; self.llm=OllamaClient(ollama_url)
        self.models={r:self.llm.get_best_model(m,FALLBACK_MODEL) for r,m in MODELS.items()}
        self.tools=[WebSearchTool(),WebReaderTool(),CodeExecutorTool(),FileReadTool(),FileWriteTool(),ListFilesTool(),CalculatorTool()]
        self.supervisor=SupervisorAgent(self.llm,self.models["supervisor"])
        self.planner=PlannerAgent(self.llm,self.models["planner"])
        self.executor=ExecutorAgent(self.llm,self.models["executor"],self.tools)
        self.learner=LearnerAgent(self.llm,self.models["learner"])
        self.presenter=PresenterAgent(self.llm,self.models["presenter"])
        self.total_steps=0; self.retries=0

    def _log(self,a,m): self.on_log(f"[{time.strftime('%H:%M:%S')}] {a}: {m}")

    def run(self, user_input):
        start=time.time(); self.total_steps=0; self.retries=0
        for a in [self.supervisor,self.planner,self.executor,self.learner,self.presenter]: a.clear_history()
        self._log("SISTEMA",f"Peticion: '{user_input[:80]}'")
        self._log("Supervisor","Analizando...")
        analysis=self.supervisor.analyze(user_input)
        tt=analysis.get("task_type","complex")
        self._log("Supervisor",f"Tarea: {tt}")
        if tt=="simple": return self._simple(user_input,analysis,start)
        return self._complex(user_input,analysis,start)

    def _simple(self,ui,an,st):
        self._log("Ejecutor","Tarea directa...")
        r=self.executor.execute_simple(an.get("description",ui)); self.total_steps+=1
        if not r.get("success"): return {"result":f"Error: {r.get('result','')}","raw_results":[r],"stats":self._st(st)}
        self._log("Learner","Evaluando...")
        ev=self.learner.final_evaluate(ui,[{"id":1,"action":an["description"],"result":r["result"],"tool_used":r["tool_used"]}])
        self._log("Presenter","Formateando...")
        return {"result":self.presenter.present_simple(ui,r["result"]),"raw_results":[{"id":1,"action":an["description"],**r}],"stats":self._st(st),"quality_score":ev.get("quality_score",0)}

    def _complex(self,ui,an,st):
        self._log("Planner","Creando plan...")
        plan=self.planner.create_plan(ui,an,[t.name for t in self.tools])
        steps=plan.get("steps",[])
        self._log("Planner",f"{len(steps)} pasos")
        for s in steps: self._log("Plan",f"  {s['id']}. {s.get('action','')[:60]}")
        sr=[]; ctx=""
        for i,step in enumerate(steps):
            self._log("Ejecutor",f"Paso {step['id']}/{len(steps)}...")
            r=self.executor.execute_step(step,ctx); self.total_steps+=1
            s={"id":step["id"],"action":step.get("action",""),**r}; sr.append(s)
            ctx+=f"\nPaso {step['id']}: {r.get('result','')[:500]}"
            if i<len(steps)-1:
                self._log("Learner",f"Evaluando paso {step['id']}...")
                ev=self.learner.evaluate_step(step,r,ctx)
                if ev.get("needs_retry") and self.retries<MAX_LEARNER_RETRIES:
                    self.retries+=1; self._log("Learner",f"Reintentando paso {step['id']}...")
                    if not ev.get("plan_correct",True):
                        self._log("Learner","Retroalimentando al Planner...")
                        rev=self.planner.revise_plan(plan,ev,sr)
                        if rev.get("steps"): steps=steps[:i+1]+rev["steps"]+steps[i+1:]; plan=rev; continue
                    r=self.executor.execute_with_feedback(step,ctx,ev); self.total_steps+=1
                    sr[-1]={"id":step["id"],"action":f"[Retry] {step.get('action','')}",**r}
                    ctx+=f"\nRetry: {r.get('result','')[:500]}"
                else: self._log("Learner",f"Paso {step['id']}: OK")
        self._log("Learner","Evaluacion final...")
        fb=self.learner.final_evaluate(ui,sr); q=fb.get("quality_score",0)
        self._log("Learner",f"Calidad: {q}/10")
        if fb.get("needs_retry") and self.retries<MAX_FEEDBACK_RETRIES+MAX_LEARNER_RETRIES:
            self._log("Feedback","Re-ejecutando..."); self.retries+=1
            c="\n".join(f"Paso {r['id']}: {r['result'][:300]}" for r in sr)
            r=self.executor.execute_with_feedback({"id":len(sr)+1,"action":f"Correccion: {fb.get('suggestion','')}"},c,fb)
            self.total_steps+=1; sr.append({"id":len(sr)+1,**r})
        self._log("Presenter","Formateando...")
        self._log("SISTEMA","Completado!")
        return {"result":self.presenter.present(ui,sr,q),"raw_results":sr,"stats":self._st(st),"quality_score":q}

    def _st(self,s): return {"total_time":round(time.time()-s,2),"total_steps":self.total_steps,"retries":self.retries}
    def get_status(self): return {"ollama_connected":self.llm.check_connection(),"available_models":self.llm.list_models(),"active_models":dict(self.models),"tools_available":[t.name for t in self.tools]}
EOF

cat > main.py << 'EOF'
#!/usr/bin/env python3
import sys,os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from core.orchestrator import DreamTeamOrchestrator

def header():
    print("\n  ============================================")
    print("       DREAM TEAM AI v1.0")
    print("  ============================================")
    print("  Supervisor -> Planner -> Executor -> Presenter")
    print("               ^ Learner <-> Feedback")
    print("  ============================================\n")

def status(o):
    s=o.get_status(); print()
    print("  [OK] Ollama" if s["ollama_connected"] else "  [ERROR] Ollama no conectado")
    if s["ollama_connected"]:
        for r,m in s["active_models"].items(): print(f"    {r}: {m}")
        print(f"  Herramientas: {', '.join(s['tools_available'])}")
    print()

def main():
    args=sys.argv[1:]
    o=DreamTeamOrchestrator()
    if "--status" in args: status(o); return
    if "--streamlit" in args: os.system("streamlit run ui/app.py"); return
    if args and not args[0].startswith("--"): print(o.run(" ".join(args))["result"]); return
    header()
    print("  Escribe tu peticion. Comandos: salir, estado\n")
    while True:
        try:
            ui=input("  [TU] > ").strip()
            if not ui: continue
            if ui.lower() in ("salir","quit","exit","q"): print("\n  Hasta luego!"); break
            if ui.lower()=="estado": status(o); continue
            r=o.run(ui)
            print(f"\n  {'='*60}\n  RESULTADO:\n  {'='*60}\n  {r['result']}\n")
            st=r.get("stats",{}); qs=r.get("quality_score",0)
            print(f"  --- {st.get('total_time',0):.1f}s | {st.get('total_steps',0)} pasos | {st.get('retries',0)} retries{' | Calidad: '+str(qs)+'/10' if qs else ''} ---")
        except KeyboardInterrupt: print("\n  Interrumpido.")
        except Exception as e: print(f"\n  Error: {e}")

if __name__=="__main__": main()
EOF

cat > ui/app.py << 'EOF'
import sys,os,time
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import streamlit as st
from core.orchestrator import DreamTeamOrchestrator
st.set_page_config(page_title="Dream Team AI",page_icon="🧠",layout="wide")
st.markdown("<style>.step-log{padding:6px 10px;margin:2px 0;border-radius:6px;font-size:12px;background:#f0fdf4;border-left:3px solid #22c55e}</style>",unsafe_allow_html=True)
if "messages" not in st.session_state: st.session_state.messages=[]
if "orch" not in st.session_state: st.session_state.orch=DreamTeamOrchestrator()
with st.sidebar:
    st.title("🧠 Dream Team AI"); st.caption("Multi-Agente con Retroalimentacion")
    s=st.session_state.orch.get_status()
    if s["ollama_connected"]: st.success("✅ Ollama conectado")
    else: st.error("❌ Ollama no conectado")
    with st.expander("Modelos"):
        for r,m in s["active_models"].items(): st.write(f"**{r}:** {m}")
    with st.expander("Herramientas"):
        for t in s["tools_available"]: st.write(f"- {t}")
    if st.button("Limpiar Chat",use_container_width=True): st.session_state.messages=[]; st.rerun()
st.title("🧠 Dream Team AI")
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if "stats" in msg:
            ss=msg["stats"]; st.caption(f"⏱ {ss.get('total_time',0):.1f}s · {ss.get('total_steps',0)} pasos")
if prompt:=st.chat_input("Que necesitas?",disabled=not s["ollama_connected"]):
    st.session_state.messages.append({"role":"user","content":prompt})
    with st.chat_message("user"): st.markdown(prompt)
    with st.chat_message("assistant"):
        with st.status("Procesando...",expanded=True):
            def lh(m): st.markdown(f'<div class="step-log">{m}</div>',unsafe_allow_html=True)
            st.session_state.orch.on_log=lh
            t0=time.time(); result=st.session_state.orch.run(prompt); elapsed=time.time()-t0
            st.divider(); c=st.columns(4)
            c[0].metric("Tiempo",f"{elapsed:.1f}s"); c[1].metric("Pasos",result.get("stats",{}).get("total_steps",0))
            c[2].metric("Reintentos",result.get("stats",{}).get("retries",0)); c[3].metric("Calidad",f"{result.get('quality_score','?')}/10")
        st.markdown(result["result"])
    st.session_state.messages.append({"role":"assistant","content":result["result"],"stats":result.get("stats",{}),"quality_score":result.get("quality_score")})
EOF

echo ""
echo "=========================================="
echo "  DREAM TEAM AI - Listo!"
echo "=========================================="
echo "  Archivos creados:"
find . -name "*.py" -not -path "./venv/*" -type f | sort | while read f; do echo "    $f"; done
echo ""
echo "  Siguientes pasos:"
echo "  1. pip install -r requirements.txt"
echo "  2. python main.py --status"
echo "  3. python main.py"
echo ""
ENDFILE
chmod +x install.sh