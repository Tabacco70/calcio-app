import streamlit as st
import json
from datetime import date
from motore import salva_tutto_su_url

def mostra_sidebar():
    budget = st.sidebar.number_input("💰 Budget Iniziale (€)", min_value=1.0, value=100.0, step=10.0)
    max_giocate_sq = st.sidebar.number_input("🛑 Max giocate per squadra", min_value=1, max_value=10, value=3, step=1)

    st.sidebar.markdown("---")
    st.sidebar.subheader("💾 Backup & Ripristino Dati")
    spese_ser = []
    for r in st.session_state.registro_spese:
        copia = dict(r)
        if isinstance(copia.get("Data"), date): copia["Data"] = copia["Data"].isoformat()
        spese_ser.append(copia)

    dati_backup = json.dumps({"squadre": st.session_state.storico_squadre, "spese": spese_ser}, ensure_ascii=False, indent=2)
    st.sidebar.download_button("📥 Scarica Backup (.json)", data=dati_backup, file_name=f"backup_calcio_{date.today().isoformat()}.json", mime="application/json")

    file_caricato = st.sidebar.file_uploader("📤 Carica Backup (.json)", type=["json"])
    if file_caricato is not None and st.sidebar.button("✅ Ripristina Dati dal File"):
        try:
            contenuto = json.load(file_caricato)
            st.session_state.storico_squadre = contenuto.get("squadre", {})
            spese_ripr = []
            for item in contenuto.get("spese", []):
                if "Data" in item: item["Data"] = date.fromisoformat(str(item["Data"]))
                spese_ripr.append(item)
            st.session_state.registro_spese = spese_ripr
            salva_tutto_su_url()
            st.sidebar.success("Dati ripristinati!")
            st.rerun()
        except Exception as e:
            st.sidebar.error(f"Errore: {e}")

    st.sidebar.markdown("---")
    if st.sidebar.button("🗑️ Azzera Tutte le Giocate"):
        st.session_state.storico_squadre = {}
        salva_tutto_su_url()
        st.rerun()

    if st.sidebar.button("🔄 Svuota Cache Quote"):
        st.cache_data.clear()
        st.sidebar.success("Cache svuotata!")

    return budget, max_giocate_sq
