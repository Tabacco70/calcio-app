import streamlit as st
import pandas as pd
from datetime import timedelta, date
from motore import carica_dati, salva_tutto_su_url

def verifica_esito_singolo(df, casa, trasf, esito, data_giocata):
    m = df[(df['HomeTeam'] == casa) & (df['AwayTeam'] == trasf)]
    if len(m) == 0: return "IN_CORSO"
    riga = m.iloc[-1]
    if 'Date' in df.columns:
        try:
            if pd.to_datetime(riga['Date'], dayfirst=True).date() < data_giocata: return "IN_CORSO"
        except Exception: pass
    hg, ag = int(riga['FTHG']), int(riga['FTAG'])
    es = esito.replace("Segno ", "").strip()
    if es == "1": ok = (hg > ag)
    elif es == "X": ok = (hg == ag)
    elif es == "2": ok = (hg < ag)
    elif es == "Over 2.5": ok = ((hg + ag) > 2)
    elif es == "Under 2.5": ok = ((hg + ag) <= 2)
    elif es == "Gol (GG)": ok = (hg > 0 and ag > 0)
    elif es == "NoGol (NG)": ok = (hg == 0 or ag == 0)
    else: return "IN_CORSO"
    return "VINTA" if ok else "PERSA"

def controlla_tutte_le_giocate():
    st.cache_data.clear()
    aggiornate = 0
    for r in st.session_state.registro_spese:
        dett = str(r.get("Dettagli", "")).strip()
        if not dett or r.get("Stato") in ["✅ VINTA", "❌ PERSA"]: continue
        stati_ev, squadre_coinvolte = [], []
        for ev in dett.split("~"):
            parti = ev.split("^")
            if len(parti) == 4:
                squadre_coinvolte.append((parti[1], parti[2]))
                df = carica_dati(parti[0])
                stati_ev.append(verifica_esito_singolo(df, parti[1], parti[2], parti[3], r["Data"]) if not df.empty else "IN_CORSO")
        if not stati_ev: continue
        if "PERSA" in stati_ev:
            r["Stato"], r["Vinto (€)"] = "❌ PERSA", 0.0
            for c_n, t_n in squadre_coinvolte:
                if st.session_state.storico_squadre.get(c_n, 0) > 0:
                    st.session_state.storico_squadre[c_n] -= 1
                if st.session_state.storico_squadre.get(t_n, 0) > 0:
                    st.session_state.storico_squadre[t_n] -= 1
            aggiornate += 1
        elif all(s == "VINTA" for s in stati_ev):
            r["Stato"] = "✅ VINTA"
            if float(r.get("Potenziale (€)", 0.0)) > 0: r["Vinto (€)"] = float(r["Potenziale (€)"])
            aggiornate += 1
    salva_tutto_su_url()
    return aggiornate

def mostra_tab4():
    st.subheader("💶 Registro Spese & Verifica Automatica Risultati")
    if st.button("🔄 Verifica Risultati Partite Concluse (0 Crediti API)", type="primary"):
        with st.spinner("Controllo risultati ufficiali..."):
            n_agg = controlla_tutte_le_giocate()
            if n_agg > 0:
                st.success(f"Aggiornate {n_agg} giocate (e scalato -1 alle squadre delle schedine perse)!")
                st.rerun()
            else:
                st.info("Nessun nuovo risultato definitivo trovato.")

    with st.expander("➕ Aggiungi spesa manuale"):
        with st.form("nuova_spesa", clear_on_submit=True):
            sp1, sp2, sp3, sp4 = st.columns(4)
            sp_data = sp1.date_input("Data giocata", value=date.today())
            sp_desc = sp2.text_input("Descrizione", value="Giocata Manuale")
            sp_euro = sp3.number_input("Speso (€)", min_value=0.0, value=5.0, step=1.0)
            sp_vinto = sp4.number_input("Vinto (€)", min_value=0.0, value=0.0, step=1.0)
            if st.form_submit_button("Salva"):
                st.session_state.registro_spese.append({"Data": sp_data, "Descrizione": sp_desc, "Speso (€)": float(sp_euro), "Vinto (€)": float(sp_vinto), "Potenziale (€)": float(sp_vinto), "Stato": "✅ VINTA" if sp_vinto > 0 else "⏳ In corso", "Dettagli": ""})
                salva_tutto_su_url()
                st.rerun()

    st.markdown("---")
    tipo_filtro = st.radio("Periodo di calcolo bilancio:", ["Dall'inizio (Totale)", "Da data a data specifica"], horizontal=True)
    lista_spese = st.session_state.registro_spese
    if lista_spese:
        df_sp = pd.DataFrame(lista_spese)
        df_sp["Data"] = pd.to_datetime(df_sp["Data"]).dt.date
        if tipo_filtro == "Da data a data specifica":
            fd1, fd2 = st.columns(2)
            sp_da = fd1.date_input("Dal giorno", value=date.today() - timedelta(days=30), key="sp_da")
            sp_a = fd2.date_input("Al giorno", value=date.today(), key="sp_a")
            df_filtrato = df_sp[(df_sp["Data"] >= sp_da) & (df_sp["Data"] <= sp_a)]
        else:
            df_filtrato = df_sp

        tot_speso, tot_vinto = df_filtrato["Speso (€)"].sum(), df_filtrato["Vinto (€)"].sum()
        netto = tot_vinto - tot_speso
        k1, k2, k3 = st.columns(3)
        k1.metric("Totale Speso", f"{tot_speso:.2f} €")
        k2.metric("Totale Incassato", f"{tot_vinto:.2f} €")
        k3.metric("Bilancio Netto", f"{netto:+.2f} €", delta=f"{netto:+.2f} €")

        st.markdown("### 📋 Dettaglio Schedine Giocate")
        for idx, r in df_filtrato.iloc[::-1].iterrows():
            stato_r = r.get("Stato", "⏳ In corso")
            speso_r = float(r.get("Speso (€)", 0.0))
            pot_r = float(r.get("Potenziale (€)", 0.0))
            vinto_r = float(r.get("Vinto (€)", 0.0))
            titolo_card = f"{stato_r} | {r['Data']} | Speso: {speso_r:.2f}€ (Pot: {pot_r:.2f}€)"
            with st.expander(titolo_card, expanded=True):
                st.markdown(f"**Origine:** {r['Descrizione'].split(':')[0]}")
                dett = str(r.get("Dettagli", "")).strip()
                if dett:
                    for ev in dett.split("~"):
                        parti = ev.split("^")
                        if len(parti) == 4:
                            st.markdown(f"⚽ **{parti[1]} vs {parti[2]}** ➡️ `{parti[3]}`")
                else:
                    st.write(r["Descrizione"])
                if vinto_r > 0:
                    st.success(f"💰 Incassato: **{vinto_r:.2f} €**")

        st.markdown("---")
        with st.expander("✏️ Modifica manuale importi o elimina righe"):
            col_vis = [c for c in ["Data", "Stato", "Descrizione", "Speso (€)", "Potenziale (€)", "Vinto (€)"] if c in df_filtrato.columns]
            df_sp_edit = st.data_editor(df_filtrato[col_vis], num_rows="dynamic", use_container_width=True, key="editor_spese")
            if st.button("💾 Salva Modifiche Tabella"):
                for idx, row in df_sp_edit.iterrows():
                    for c in col_vis: df_sp.loc[idx, c] = row[c]
                df_sp = df_sp.loc[df_sp.index.isin(df_sp_edit.index) | ~df_sp.index.isin(df_filtrato.index)]
                st.session_state.registro_spese = df_sp.to_dict("records")
                salva_tutto_su_url()
                st.success("Modifiche salvate!")
                st.rerun()
    else:
        st.info("Nessuna giocata salvata finora.")
# FINE FILE
