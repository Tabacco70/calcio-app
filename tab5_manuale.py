import streamlit as st
import pandas as pd
from datetime import date
from motore import CAMPIONATI, carica_dati, mostra_riepilogo_giocate, salva_tutto_su_url, chiave_giocata, verifica_schedina_esistente

def mostra_tab5(max_giocate_sq):
    mostra_riepilogo_giocate(max_giocate_sq)
    st.subheader("✍️ Inserisci o Modifica una Schedina Manuale")
    st.caption("Aggiungi le partite, modifica quote/squadre nella bozza o correggi il moltiplicatore finale prima di salvare.")

    if "bozza_manuale" not in st.session_state:
        st.session_state.bozza_manuale = list()

    c_camp = st.selectbox("Campionato partita:", list(CAMPIONATI.keys()), key="man_camp")
    code_m = CAMPIONATI[c_camp]["code"]
    df_m = carica_dati(code_m)

    if not df_m.empty:
        sq_m = sorted(df_m['HomeTeam'].unique())
        col1, col2 = st.columns(2)
        casa_m = col1.selectbox("Squadra Casa:", sq_m, index=0, key="man_casa")
        trasf_m = col2.selectbox("Squadra Ospite:", sq_m, index=1 if len(sq_m) > 1 else 0, key="man_trasf")

        col3, col4, col5 = st.columns(3)
        esito_m = col3.selectbox("Pronostico giocato:", ("Segno 1", "Segno X", "Segno 2", "Over 2.5", "Under 2.5", "Gol (GG)", "NoGol (NG)"), key="man_esito")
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
                    "Campionato": c_camp,
                    "code": code_m,
                    "casa": casa_m,
                    "trasf": trasf_m,
                    "Esito": esito_m,
                    "Quota": float(quota_m),
                    "DataOra": ora_m.strip()
                })
                st.rerun()

    if st.session_state.bozza_manuale:
        st.markdown("---")
        st.markdown("**📋 Modifica Partite, Esiti o Quote nella Bozza (o elimina righe):**")
        df_bozza = pd.DataFrame(st.session_state.bozza_manuale)
        
        edited_bozza = st.data_editor(
            df_bozza[["Campionato", "casa", "trasf", "Esito", "Quota", "DataOra"]],
            column_config={
                "Campionato": st.column_config.SelectboxColumn("Campionato", options=list(CAMPIONATI.keys()), required=True),
                "casa": st.column_config.TextColumn("Squadra Casa", required=True),
                "trasf": st.column_config.TextColumn("Squadra Ospite", required=True),
                "Esito": st.column_config.SelectboxColumn("Esito", options=("Segno 1", "Segno X", "Segno 2", "Over 2.5", "Under 2.5", "Gol (GG)", "NoGol (NG)"), required=True),
                "Quota": st.column_config.NumberColumn("Quota", min_value=1.01, max_value=100.0, step=0.01, format="%.2f"),
                "DataOra": st.column_config.TextColumn("Data/Ora")
            },
            num_rows="dynamic",
            use_container_width=True,
            key="editor_bozza_man"
        )

        if len(edited_bozza) > 0:
            q_calc = 1.0
            lista_check = list()
            for _, row in edited_bozza.iterrows():
                q_calc *= float(row["Quota"])
                lista_check.append((str(row["casa"]), str(row["trasf"]), str(row["Esito"])))

            esiste_m, msg_dup_m = verifica_schedina_esistente(lista_check)
            if esiste_m:
                st.error(f"🚫 Attenzione: {msg_dup_m}!")

            st.markdown("**💶 Imposta Importo e Moltiplicatore Finale (modificabile es. con Bonus):**")
            b1, b2, b3 = st.columns(3)
            imp_man = b1.number_input("Importo Giocato (€):", min_value=0.1, value=5.0, step=0.5, key="imp_man")
            molt_finale = b2.number_input("Moltiplicatore / Quota Totale:", min_value=1.01, value=round(q_calc, 2), step=0.05, format="%.2f", key="molt_man")
            vinc_pot = round(imp_man * molt_finale, 2)
            b3.metric("Vincita Potenziale", f"{vinc_pot:.2f} €", f"Quota calc: {q_calc:.2f}")

            col_conf, col_svuota = st.columns(2)
            if col_conf.button("📌 Salva Schedina (Verifica Auto + Bilancio)", type="primary", key="salva_man"):
                if esiste_m:
                    st.warning("Hai già salvato questa identica schedina! Modifica almeno una partita o un esito prima di procedere.")
                else:
                    dett_list, nomi_list = list(), list()
                    for _, row in edited_bozza.iterrows():
                        camp_sel = row["Campionato"]
                        cd_sel = CAMPIONATI.get(camp_sel, {"code": "I1"})["code"]
                        c_sel = str(row["casa"]).strip()
                        t_sel = str(row["trasf"]).strip()
                        es_sel = str(row["Esito"]).strip()
                        dt_sel = str(row["DataOra"]).strip()

                        kc = chiave_giocata(c_sel, es_sel)
                        kt = chiave_giocata(t_sel, es_sel)
                        st.session_state.storico_squadre[kc] = st.session_state.storico_squadre.get(kc, 0) + 1
                        st.session_state.storico_squadre[kt] = st.session_state.storico_squadre.get(kt, 0) + 1
                        dett_list.append(f"{cd_sel}^{c_sel}^{t_sel}^{es_sel}^{dt_sel}")
                        nomi_list.append(f"{c_sel}-{t_sel} ({es_sel})")

                    tipo = "Singola" if len(edited_bozza) == 1 else f"Multipla ({len(edited_bozza)})"
                    st.session_state.registro_spese.append({
                        "Data": date.today(),
                        "Pagina": "Schedina Manuale",
                        "Descrizione": f"[Schedina Manuale] {tipo} Q.{molt_finale:.2f}: {', '.join(nomi_list)}",
                        "Speso (€)": float(imp_man),
                        "Vinto (€)": 0.0,
                        "Potenziale (€)": float(vinc_pot),
                        "Stato": "⏳ In corso",
                        "Dettagli": "~".join(dett_list)
                    })
                    salva_tutto_su_url()
                    st.session_state.bozza_manuale = list()
                    st.success("Schedina salvata correttamente!")
                    st.rerun()

            if col_svuota.button("🗑️ Svuota Bozza", key="svuota_man"):
                st.session_state.bozza_manuale = list()
                st.rerun()
        else:
            if st.button("🗑️ Svuota Bozza", key="svuota_man_vuota"):
                st.session_state.bozza_manuale = list()
                st.rerun()
# FINE FILE
