import psutil
import requests

OLLAMA_BASE_URL = "http://127.0.0.1:11434"
TIMEOUT = 120
MAX_RETRIES = 2

def get_ram_info():
    ram = psutil.virtual_memory()
    return {
        "total_gb": round(ram.total / (1024**3), 1),
        "free_gb": round(ram.available / (1024**3), 1),
    }

def get_ollama_models():
    try:
        resp = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5)
        return sorted([m["name"] for m in resp.json().get("models", [])])
    except:
        return []

def auto_configure():
    ram = get_ram_info()
    models = get_ollama_models()
    print(f"  RAM: {ram['total_gb']}GB total, {ram['free_gb']}GB libre")
    print(f"  Modelos: {models}")

    try:
        resp = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5)
        size_map = {m["name"]: m.get("size", 0) for m in resp.json().get("models", [])}
    except:
        size_map = {}

    by_size = sorted(models, key=lambda m: size_map.get(m, 0), reverse=True)
    code_model = [m for m in by_size if "coder" in m or "deepseek" in m]
    code_model = code_model[0] if code_model else by_size[0]
    best = by_size[0]
    fast = [m for m in by_size if m != best]
    fast = fast[0] if fast else best

    config = {
        "supervisor": best,
        "planner": fast,
        "executor": fast,
        "executor_code": code_model,
        "learner": fast,
        "presenter": fast,
    }

    print(f"  Config:")
    for role, model in config.items():
        print(f"    {role}: {model}")

    if ram["total_gb"] < 16:
        print("  ! Con 16GB+ de RAM podrias usar modelos mas potentes")
    if ram["total_gb"] >= 32:
        print("  ! Con 32GB+ podrias correr modelos de 70B parametros")
    if len(models) < 3:
        print("  ! Tienes pocos modelos. Instala mas con: ollama pull <modelo>")

    return config

MODELS = auto_configure()
FALLBACK_MODEL = get_ollama_models()[-1] if get_ollama_models() else "qwen2.5:3b"
