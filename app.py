"""Fase 6 (opcional) - Demo web. Rodar com:  streamlit run app.py"""
import streamlit as st

from regras import PREMIOS
from teoria import esperanca, variancia
from ruina import prob_ruina
from simulacao import trajetorias

st.set_page_config(page_title="Raio-X da Banca", page_icon="🎰")
st.title("🎰 Raio-X da Banca")
st.caption("Mude os prêmios da máquina e veja o que acontece com a matemática da casa.")

premio3 = st.slider("Prêmio de 3 iguais (x a aposta)", 1, 40, PREMIOS["TRES_IGUAIS"])
premio2 = st.slider("Prêmio de 2 iguais (x a aposta)", 0, 5, PREMIOS["DOIS_IGUAIS"])
premios = {"TRES_IGUAIS": premio3, "DOIS_IGUAIS": premio2, "NADA": 0}

e = float(esperanca(premios))
c1, c2, c3 = st.columns(3)
c1.metric("Retorno ao jogador", f"{e + 1:.1%}")
c2.metric("Margem da banca", f"{-e:.1%}")
c3.metric("Desvio-padrão por rodada", f"{float(variancia(premios)) ** 0.5:.2f}")

if e >= 0:
    st.error("Essa máquina favorece o JOGADOR. Nenhuma banca real funcionaria assim.")
else:
    st.success(f"A cada ficha apostada, o jogador perde em média {-e:.2f} ficha.")

st.subheader("Chance de quebrar antes de atingir a meta")
meta = st.slider("Meta (em apostas)", 20, 200, 100, step=10)
v = prob_ruina(meta, premios)
st.line_chart({"Chance de quebrar": [float(x) for x in v]})
st.caption("Eixo x: saldo inicial (em apostas). Eixo y: probabilidade de chegar a zero antes da meta.")

st.subheader("Mesma máquina, vários jogadores")
if st.button("Simular 10 jogadores"):
    caminhos = trajetorias(10, 300, meta // 2, premios)
    st.line_chart({f"Jogador {i + 1}": c for i, c in enumerate(caminhos)})
