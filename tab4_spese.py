import streamlit as st
import pandas as pd
from datetime import timedelta, date
from motore import carica_dati, salva_tutto_su_url, chiave_giocata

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
        stati_ev, voci_coinvolte = [], []
        for ev in dett.split("~"):
            parti = ev.split("^")
            if len(parti) >= 4:
                voci_coinvolte.append((parti[1], parti[2], parti[3]))
                df = carica_dati(parti[0])
                stati_ev.append(verifica_esito_singolo(df, parti[1], parti[2], parti[3], r["Data"]) if not df.empty else "IN_CORSO")
        if not stati_ev: continue
        if "PERSA" in stati_ev:
            r["Stato"], r["Vinto (€)"] = "❌ PERSA", 0.0
            for c_n, t_n, es_n in voci_coinvolte:
                kc = chiave_giocata(c_n, es_n)
                kt = chiave_giocata(t_n, es_n)
                if st.session_state.storico_squadre.get(kc, 0) > 0:
                    st.session_state.storico_squadre[kc] -= 1
                if st.session_state.storico_squadre.get(kt, 0) > 0:
                    st.session_state.storico_squadre[kt] -= 1
            aggiornate += 1
        elif all(s == "VINTA" for s in stati_ev):
            r["Stato"] = "✅ VINTA"
            if float(r.get("Potenziale (€)", 0.0)) > 0: r["Vinto (€)"] = float(r["Potenziale (€)"])
            aggiornate += 1
    salva_tutto_su_url()
    return aggiornate

def mostra_tab4():
    st.subheader("💶 Registro Spese & Verifica Risultati")
    if st.button("🔄 Verifica Risultati Concluse (0 Crediti)", type="primary"):
        with st.spinner("Controllo risultati ufficiali..."):
            n_agg = controlla_tutte_le_giocate()
            if n_agg > 0:
                st.success(f"Aggiornate {n_agg} giocate!")
                st.rerun()
            else:
                st.info("Nessun nuovo risultato definitivo trovato.")

    st.markdown("---")
    tipo_filtro = st.radio("Periodo bilancio:", ["Dall'inizio (Totale)", "Da data a data specifica"], horizontal=True)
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
        k1.metric("Speso", f"{tot_speso:.2f} €")
        k2.metric("Incassato", f"{tot_vinto:.2f} €")
        k3.metric("Netto", f"{netto:+.2f} €", delta=f"{netto:+.2f} €")

        if not df_filtrato.empty:
            with st.expander("📈 Grafici Andamento Bilancio", expanded=True):
                df_g = df_filtrato.copy()
                df_g["Netto Giorno (€)"] = df_g["Vinto (€)"] - df_g["Speso (€)"]
                df_giornaliero = df_g.groupby("Data", as_index=True)[["Speso (€)", "Vinto (€)", "Netto Giorno (€)"]].sum().sort_index()
                df_giornaliero["Bilancio Cumulativo (€)"] = df_giornaliero["Netto Giorno (€)"].cumsum()
                st.caption("Andamento Cumulativo Profitto / Perdita (€)")
                st.line_chart(df_giornaliero[["Bilancio Cumulativo (€)"]], height=220)
                st.caption("Confronto Speso vs Incassato per Giorno (€)")
                st.bar_chart(df_giornaliero[["Speso (€)", "Vinto (€)"]], height=220)

        st.markdown("### 📋 Le tue Schedine (in colonna)")
        for idx, r in df_filtrato.iloc[::-1].iterrows():
            with st.container(border=True):
                stato_r = r.get("Stato", "⏳ In corso")
                speso_r = float(r.get("Speso (€)", 0.0))
                pot_r = float(r.get("Potenziale (€)", 0.0))
                vinto_r = float(r.get("Vinto (€)", 0.0))
                origine = r['Descrizione'].split(':')[0]

                st.markdown(f"**{stato_r}** — 📅 Giocata il `{r['Data']}`")
                st.caption(f"Provenienza: {origine}")
                st.markdown(f"💶 Speso: **{speso_r:.2f} €** | 🎯 Vincita Pot.: **{pot_r:.2f} €**")

                dett = str(r.get("Dettagli", "")).strip()
                if dett:
                    for ev in dett.split("~"):
                        parti = ev.split("^")
                        if len(parti) >= 5 and parti[4]:
                            st.markdown(f"• 🕒 `{parti[4]}` | **{parti[1]} vs {parti[2]}** ➡️ `{parti[3]}`")
                        elif len(parti) >= 4:
                            st.markdown(f"• **{parti[1]} vs {parti[2]}** ➡️ `{parti[3]}`")
                else:
                    st.write(r["Descrizione"])

                if vinto_r > 0:
                    st.success(f"💰 Incassato: **{vinto_r:.2f} €**")

                c_mod1, c_mod2, c_del = st.columns([1.2, 1, 1])
                nuovo_vinto = c_mod1.number_input("Aggiorna Vinto (€)", min_value=0.0, value=vinto_r, step=1.0, key=f"v_{idx}")
                if c_mod2.button("💾 Salva", key=f"s_{idx}"):
                    st.session_state.registro_spese[idx]["Vinto (€)"] = float(nuovo_vinto)
                    if nuovo_vinto > 0:
                        st.session_state.registro_spese[idx]["Stato"] = "✅ VINTA"
                    salva_tutto_su_url()
                    st.rerun()
                if c_del.button("🗑️ Elimina", key=f"d_{idx}"):
                    st.session_state.registro_spese.pop(idx)
                    salva_tutto_su_url()
                    st.rerun()
    else:
        st.info("Nessuna giocata salvata finora.")
# FINE FILE
