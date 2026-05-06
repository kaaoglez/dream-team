import requests
from bs4 import BeautifulSoup
from core.tool import BaseTool

class WebSearchTool(BaseTool):
    def __init__(self):
        super().__init__(
            name="web_search",
            description="Busca en internet usando DuckDuckGo. Uso: web_search <consulta>"
        )

    def execute(self, query: str) -> str:
        try:
            headers = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"}
            s = requests.Session()
            s.get("https://lite.duckduckgo.com/lite/", headers=headers, timeout=15)
            r = s.post("https://lite.duckduckgo.com/lite/", data={"q": query}, headers=headers, timeout=15)
            soup = BeautifulSoup(r.text, "html.parser")
            trs = soup.find_all("tr")
            results = []
            for i, tr in enumerate(trs):
                text = tr.get_text(strip=True)
                if text and text[0].isdigit() and "." in text[:4]:
                    title = text
                    dot_idx = title.find(".")
                    if dot_idx > 0:
                        title = title[dot_idx + 1:].strip()
                    snippet = trs[i + 1].get_text(strip=True) if i + 1 < len(trs) else ""
                    url_text = trs[i + 2].get_text(strip=True) if i + 2 < len(trs) else ""
                    if url_text and not url_text.startswith("http"):
                        url = "https://" + url_text
                    else:
                        url = url_text
                    results.append({"title": title, "body": snippet, "href": url})
            if results:
                texto = []
                for res in results[:5]:
                    texto.append("- " + res["title"] + "\n  " + res["body"] + "\n  URL: " + res["href"])
                return "\n\n".join(texto)
            return "No se encontraron resultados."
        except Exception as e:
            return "Error en busqueda: " + str(e)

class WebReaderTool(BaseTool):
    def __init__(self):
        super().__init__(
            name="web_reader",
            description="Lee el contenido de una pagina web. Uso: web_reader <url>"
        )

    def execute(self, url: str) -> str:
        try:
            r = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
            soup = BeautifulSoup(r.text, "html.parser")
            for tag in soup(["script", "style", "nav", "footer"]):
                tag.decompose()
            texto = soup.get_text(separator="\n", strip=True)[:6000]
            return texto[:6000] if texto else "No se pudo extraer contenido."
        except Exception as e:
            return "Error leyendo pagina: " + str(e)
