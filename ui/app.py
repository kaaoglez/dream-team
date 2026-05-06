import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
from core.orchestrator import DreamTeamOrchestrator

st.set_page_config(page_title="Dream Team AI", page_icon="🤖", layout="wide")
st.title("🤖 Dream Team AI")
st.markdown("Sistema multi-agente con Ollama")

if "orchestrator" not in st.session_state:
    st.session_state.orchestrator = DreamTeamOrchestrator()

query = st.text_input("¿Qué necesitas?", placeholder="Escribe tu tarea aquí...")

if st.button("🚀 Ejecutar", type="primary") and query:
    with st.spinner("Dream Team trabajando..."):
        try:
            resultado = st.session_state.orchestrator.run(query)
            st.markdown(resultado)
        except Exception as e:
            st.error(f"Error: {e}")

with st.expander("⚙️ Configuración"):
    model = st.text_input("Modelo Ollama", value="qwen2.5:7b")
    st.caption("Asegúrate de que Ollama esté ejecutándose: ollama serve")