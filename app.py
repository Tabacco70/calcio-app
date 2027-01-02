import streamlit as st
import requests
from motore import carica_da_url, carica_spese_da_url, salva_tutto_su_url, get_lista_chiavi_api, verifica_crediti_gratuiti
from risultati_engine import controlla_tutte_le_giocate
from sidebar import mostra_sidebar
from tab_crea import mostra_tab_crea
from tab1_sisal import mostra_tab1
from tab3_top import mostra_tab3
from tab4_spese import mostra_tab4
from tab5_manuale import mostra_tab5

st.set_page_config(page_title="Analisi Calcio & Value Bet", page_icon="⚽", layout="wide")

def _controlla_aggiornamento_github():
    token = st.secrets.get("GITHUB_TOKEN", "")
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"} if token else {}
    try:
        res = requests.get("https://github.com", headers=headers, timeout=5)
        if res.status_code == 200:
            sha_remoto = res.json().get("sha", "")[:7]
            sha_locale = st.session_state.get("ultimo_sha_gh", "")
            if sha_remoto and sha_locale and sha_remoto != sha_locale:
                st.cache_data.clear()
                st.session_state["ultimo_sha_gh"] = sha_remoto
                st.session_state.storico_squadre = carica_da_url()
                st.session_state.registro_spese = carica_spese_da_url()
                st.toast(f"🔄 App aggiornata alla versione {sha_remoto}!", icon="✅")
                st.rerun()
            elif sha_remoto:
                st.session_state["ultimo_sha_gh"] = sha_remoto
    except:
        pass

if "storico_squadre" not in st.session_state:
    st.session_state.storico_squadre = carica_da_url()
if "registro_spese" not in st.session_state:
    st.session_state.registro_spese = carica_spese_da_url()
if "ultima_multipla" not in st.session_state:
    st.session_state.ultima_multipla = []
if "rem_api" not in st.session_state or not str(st.session_state.rem_api).isdigit():
    st.session_state.rem_api = verifica_crediti_gratuiti()

_controlla_aggiornamento_github()

if "check_avvio_fatto" not in st.session_state:
    st.session_state["check_avvio_fatto"] = True
    if any(r.get("Stato") == "⏳ In corso" for r in st.session_state.registro_spese):
        n_agg = controlla_tutte_le_giocate()
        if n_agg > 0:
            st.toast(f"⚽ Aggiornate in automatico {n_agg} schedine concluse!", icon="💰")

st.title("⚽ Analisi Calcio & Value Bet")
budget, max_giocate_sq = mostra_sidebar()

tot_speso = sum(float(r.get("Speso (€)", 0.0)) for r in st.session_state.registro_spese)
tot_vinto = sum(float(r.get("Vinto (€)", 0.0)) for r in st.session_state.registro_spese)
saldo_attuale = round(budget - tot_speso + tot_vinto, 2)
in_corso_cnt = sum(1 for r in st.session_state.registro_spese if r.get("Stato") == "⏳ In corso")
rem_str = str(st.session_state.get("rem_api", "N/D"))
semaforo = "🟢" if rem_str.isdigit() and int(rem_str) > 100 else ("🟡" if rem_str.isdigit() and int(rem_str) > 30 else ("🔴" if rem_str.isdigit() else "⚪"))
idx_k = int(st.session_state.get("api_key_idx", 0)) + 1
tot_k = len(get_lista_chiavi_api())

c1, c2, c3, c4 = st.columns(4)
c1.metric("💰 Saldo Attuale", f"{saldo_attuale:.2f} €", f"{tot_vinto - tot_speso:+.2f} €")
c2.metric("⏳ Schedine in Corso", f"{in_corso_cnt}")
c3.metric("🔑 Chiave API Attiva", f"#{idx_k} di {tot_k}")
with c4:
    st.metric(f"{semaforo} Crediti API Totali", rem_str)
    if st.button("🔄 Aggiorna Crediti", key="btn_refresh_crediti"):
        st.session_state.rem_api = verifica_crediti_gratuiti()
        salva_tutto_su_url()
        st.rerun()

tab_crea, tab_verifica, tab_mano, tab_bilancio = st.tabs([
    "🎯 Crea Giocata",
    "🔍 Verifica & Top",
    "✍️ Aggiungi a Mano",
    "💶 Bilancio & Live"
])

with tab_crea:
    mostra_tab_crea(max_giocate_sq)

with tab_verifica:
    modo_ver = st.radio("Cosa vuoi fare?", ("🏆 Giocate Inedite (≥ 60%)", "🔎 Analizza Partita Singola"), horizontal=True, key="modo_tab_ver")
    st.markdown("---")
    if modo_ver.startswith("🏆"):
        mostra_tab3(max_giocate_sq)
    else:
        mostra_tab1(budget, max_giocate_sq)

with tab_mano:
    mostra_tab5(max_giocate_sq)

with tab_bilancio:
    mostra_tab4()
