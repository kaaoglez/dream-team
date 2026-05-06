import sys
sys.path.insert(0, sys.path[0])
from tools.web_search import WebSearchTool
from tools.web_reader import WebReaderTool
import re

ws = WebSearchTool()
wr = WebReaderTool()

search = ws.execute("10 paises mas poblados 2024")
print("=== SEARCH ===")
print(search[:500])
print()

urls = re.findall(r'URL:\s*(https?://[^\s]+)', search)
if urls:
    print("=== READING ===", urls[0])
    content = wr.execute(urls[0])
    print(content[:1000])
