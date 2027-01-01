import streamlit as st
from motore import carica_da_url, carica_spese_da_url, carica_sistemi_da_url
from sidebar import mostra_sidebar
from tab1_sisal import mostra_tab1
from tab2_multipla import mostra_tab2
from tab3_top import mostra_tab3
from tab4_spese import mostra_tab4
from tab5_manuale import mostra_tab5
from tab6_sistema import mostra_tab6

st.set_page_config(page_title="Analisi Calcio & Value Bet", page_icon="⚽", layout="wide")

if "storico_squadre" not in st.session_state: st.session_state.storico_squadre = carica_da_url()
if "storico_sistemi" not in st.session_state: st.session_state.storico_sistemi = carica_sistemi_da_url()
if "registro_spese" not in st.session_state: st.session_state.registro_spese = carica_spese_da_url()
if "ultima_multipla" not in st.session_state: st.session_state.ultima_multipla = list()
if "rem_api" not in st.session_state: st.session_state.rem_api = "N/D"

st.title("⚽ Analisi Calcio & Value Bet")
budget, max_giocate_sq = mostra_sidebar()

tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(["🔍 Verifica Sisal", "🤖 Multipla Auto", "🏆 Top Pronostici", "🎯 Value Bet & Sistema", "✍️ Schedina Manuale", "💶 Spese & Bilancio"])

with tab1: mostra_tab1(budget, max_giocate_sq)
with tab2: mostra_tab2(budget, max_giocate_sq)
with tab3: mostra_tab3(max_giocate_sq)
with tab4: mostra_tab6(max_giocate_sq)
with tab5: mostra_tab5(max_giocate_sq)
with tab6: mostra_tab4()
