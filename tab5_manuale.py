import streamlit as st
import pandas as pd
from datetime import date
from motore import CAMPIONATI, carica_dati, mostra_riepilogo_giocate, salva_tutto_su_url, chiave_giocata

def mostra_tab5(max_giocate_sq):
    mostra_riepilogo_giocate(max_giocate_sq)
    st.subheader("✍️ Inserisci una Schedina Giocata da Te")
    st.caption("Componi la tua singola o multipla personalizzata: verrà conteggiata su Squadra + Esito, contabilizzata e verificata in automatico.")

    if "bozza_manuale" not in st.session_state:
        st.session_state.bozza_manuale = []

    c_camp = st.selectbox("Campionato partita:", list(CAMPIONATI.keys()), key="man_camp")
    code_m = CAMPIONATI[c_camp]["code"]
    df_m = carica_dati(code_m)

    if not df_m.empty:
        sq_m = sorted(df_m['HomeTeam'].unique())
        col1, col2 = st.columns(2)
        casa_m = col1.selectbox("Squadra Casa:", sq_m, index=0, key="man_casa")
        trasf_m = col2.selectbox("Squadra Ospite:", sq_m, index=1 if len(sq_m) > 1 else 0, key="man_trasf")

        col3, col4, col5 = st.columns([1.5, 1, 1.2])
        esito_m = col3.selectbox("Pronostico giocato:", ["Segno 1", "Segno X", "Segno 2", "Over 2.5", "Under 2.5", "Gol (GG)", "NoGol (NG)"], key="man_esito")
        quota_m = col4.number_input("Quota:", min_value=1.01, value=1.75, step=0.05, key="man_quota")
        ora_m = col5.text_input("Data/Ora (es. 04/01 15:00):", value="", key="man_ora")

        kc = chiave_giocata(casa_m, esito_m)
        kt = chiave_giocata(trasf_m, esito_m)
        gc = st.session_state.storico_squadre.get(kc, 0)
        gt = st.session_state.storico_squadre.get(kt, 0)
        if gc >= max_giocate_sq or gt >= max_giocate_sq:
            st.warning(f"⚠️ Limite raggiunto su `{esito_m}`: {casa_m} ({gc}/{max_giocate_sq}) | {trasf_m} ({gt}/{max_giocate_sq})")
        else:
            st.caption(f"Conteggio su `{esito_m}`: {casa_m} ({gc}/{max_giocate_sq}) | {trasf_m} ({gt}/{max_giocate_sq})")

        if st.button("➕ Aggiungi Partita alla Schedina", key="btn_add_man"):
            if casa_m == trasf_m:
                st.error("Seleziona due squadre diverse!")
            else:
                st.session_state.bozza_manuale.append({
                    "Campionato": c_camp.split(" - ")[1],
                    "code": code_m,
                    "casa": casa_m,
                    "trasf": trasf_m,
                    "Partita": f"{casa_m} vs {trasf_m}",
                    "Esito": esito_m,
                    "Quota": float(quota_m),
                    "DataOra": ora_m.strip()
                })
                st.rerun()

    if st.session_state.bozza_manuale:
        st.markdown("---")
        st.markdown("**📋 Partite nella tua schedina attuale:**")
        df_bozza = pd.DataFrame(st.session_state.bozza_manuale)
        st.table(df_bozza[["Campionato", "Partita", "Esito", "Quota", "DataOra"]])

        q_tot = 1.0
        for q in df_bozza["Quota"]:
            q_tot *= float(q)

        b1, b2, b3 = st.columns([1.2, 1.2, 1.6])
        imp_man = b1.number_input("Importo Giocato (€):", min_value=0.5, value=5.0, step=1.0, key="imp_man")
        vinc_pot = round(imp_man * q_tot, 2)
        b2.metric("Quota Totale", f"{q_tot:.2f}", f"Vincita: {vinc_pot:.2f} €")

        col_conf, col_svuota = st.columns(2)
        if col_conf.button("📌 Salva Schedina (Verifica Auto + Bilancio)", type="primary", key="salva_man"):
            dett_list, nomi_list = [], []
            for it in st.session_state.bozza_manuale:
                kc = chiave_giocata(it["casa"], it["Esito"])
                kt = chiave_giocata(it["trasf"], it["Esito"])
                st.session_state.storico_squadre[kc] = st.session_state.storico_squadre.get(kc, 0) + 1
                st.session_state.storico_squadre[kt] = st.session_state.storico_squadre.get(kt, 0) + 1
                dett_list.append(f"{it['code']}^{it['casa']}^{it['trasf']}^{it['Esito']}^{it['DataOra']}")
                nomi_list.append(f"{it['casa']}-{it['trasf']} ({it['Esito']})")

            tipo = "Singola" if len(df_bozza) == 1 else f"Multipla ({len(df_bozza)})"
            st.session_state.registro_spese.append({
                "Data": date.today(),
                "Pagina": "Schedina Manuale",
                "Descrizione": f"[Schedina Manuale] {tipo} Q.{q_tot:.2f}: {', '.join(nomi_list)}",
                "Speso (€)": float(imp_man),
                "Vinto (€)": 0.0,
                "Potenziale (€)": float(vinc_pot),
                "Stato": "⏳ In corso",
                "Dettagli": "~".join(dett_list)
            })
            salva_tutto_su_url()
            st.session_state.bozza_manuale = []
            st.success("Schedina salvata correttamente!")
            st.rerun()

        if col_svuota.button("🗑️ Svuota Bozza", key="svuota_man"):
            st.session_state.bozza_manuale = []
            st.rerun()
# FINE FILE
