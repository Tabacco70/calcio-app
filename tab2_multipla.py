import streamlit as st
import pandas as pd
from datetime import datetime, timezone, timedelta, date
from motore import CAMPIONATI, norm, carica_dati, scarica_quote, calcola_prob, estrai_q, calcola_kelly, mostra_riepilogo_giocate, salva_tutto_su_url, chiave_giocata, estrai_singole_gia_giocate, verifica_schedina_esistente

def mostra_tab2(budget, max_giocate_sq):
    mostra_riepilogo_giocate(max_giocate_sq)
    st.subheader("Generatore Multipla Auto-Bilanciata & Modificabile")
    oggi = (datetime.now(timezone.utc) + timedelta(hours=1)).date()
    d1_col, d2_col = st.columns(2)
    d_da = d1_col.date_input("Dal giorno", value=oggi, key="m_da")
    d_a = d2_col.date_input("Al giorno", value=oggi + timedelta(days=7), key="m_a")
    s1, s2, s3 = st.columns(3)
    min_pq = s1.slider("Prob. Min Quota %", 30, 85, 55, 5)
    min_pm = s2.slider("Prob. Min Tua %", 45, 90, 65, 5)
    target_pcomb = s3.slider("Prob. Combinata Min % (Auto N. Partite)", 15, 70, 35, 5)
    solo_top = st.checkbox("Scansiona solo Top 6 Campionati (risparmia crediti API)", value=True)
    escludi_giocate = st.checkbox("Escludi partite/esiti già presenti nelle schedine salvate", value=True)

    if st.button("🚀 Genera Multipla Ottimizzata", type="primary"):
        with st.spinner("Analisi partite..."):
            cand, rem_u = [], "N/D"
            gia_giocate = estrai_singole_gia_giocate() if escludi_giocate else set()
            for nc, inf in CAMPIONATI.items():
                if solo_top and not inf["top"]: continue
                df = carica_dati(inf["code"])
                if len(df) < 10: continue
                sqs = df['HomeTeam'].unique()
                dati_o, rem = scarica_quote(inf["odds"])
                if str(rem).isdigit(): rem_u = rem
                for ev in dati_o:
                    try:
                        dt_it = datetime.fromisoformat(ev.get('commence_time', '').replace("Z", "+00:00")) + timedelta(hours=1)
                        if dt_it < datetime.now(timezone.utc) + timedelta(hours=1) or not (d_da <= dt_it.date() <= d_a): continue
                        d_ora = dt_it.strftime("%d/%m %H:%M")
                    except Exception: continue
                    ha, aa = ev.get('home_team', '').lower(), ev.get('away_team', '').lower()
                    cc = next((s for s in sqs if norm(s) in ha or ha in norm(s)), None)
                    tc = next((s for s in sqs if norm(s) in aa or aa in norm(s)), None)
                    if cc and tc and cc != tc:
                        res, qev = calcola_prob(df, cc, tc), estrai_q(ev)
                        ms, best_sc = None, -999
                        for sg in ["1", "X", "2", "Over 2.5", "Under 2.5"]:
                            esito_lbl = f"Segno {sg}" if sg in ["1", "X", "2"] else sg
                            if (cc.lower(), tc.lower(), esito_lbl.lower()) in gia_giocate:
                                continue
                            if st.session_state.storico_squadre.get(chiave_giocata(cc, esito_lbl), 0) >= max_giocate_sq: continue
                            if st.session_state.storico_squadre.get(chiave_giocata(tc, esito_lbl), 0) >= max_giocate_sq: continue
                            q, p = qev[sg], res[sg]
                            if q > 1.05:
                                pq, ev_v = (1/q)*100, ((p/100)*q - 1)*100
                                if pq >= min_pq and p >= min_pm and p > pq:
                                    sc = p + (ev_v * 0.5)
                                    if sc > best_sc:
                                        best_sc = sc
                                        ms = {"Gioca": True, "Data": d_ora, "Campionato": nc, "code": inf["code"], "Partita": f"{cc} vs {tc}", "casa": cc, "trasf": tc, "Esito": esito_lbl, "Quota": float(q), "Tua Prob.": f"{p:.1f}%", "p_num": float(p)}
                        if ms: cand.append(ms)
            if not cand:
                st.warning("Nessuna nuova partita disponibile.")
                st.session_state.ultima_multipla = []
            else:
                cand.sort(key=lambda x: x["p_num"], reverse=True)
                sel, qt, pc = [], 1.0, 1.0
                conteggio_temp = dict(st.session_state.storico_squadre)
                for it in cand:
                    kc = chiave_giocata(it["casa"], it["Esito"])
                    kt = chiave_giocata(it["trasf"], it["Esito"])
                    if conteggio_temp.get(kc, 0) >= max_giocate_sq or conteggio_temp.get(kt, 0) >= max_giocate_sq: continue
                    npc, nqt = pc * (it["p_num"] / 100.0), qt * it["Quota"]
                    if npc >= (target_pcomb / 100.0) and (npc * 100) > (100 / nqt):
                        sel.append(it); qt, pc = nqt, npc
                        conteggio_temp[kc] = conteggio_temp.get(kc, 0) + 1
                        conteggio_temp[kt] = conteggio_temp.get(kt, 0) + 1
                    else:
                        if not sel:
                            sel.append(it); qt, pc = nqt, npc
                            conteggio_temp[kc] = conteggio_temp.get(kc, 0) + 1
                            conteggio_temp[kt] = conteggio_temp.get(kt, 0) + 1
                        break
                st.session_state.ultima_multipla = sel
                st.session_state.rem_api = rem_u

    if st.session_state.ultima_multipla:
        st.info(f"✏️ Modifica quote o deseleziona partite | Crediti API: **{st.session_state.rem_api}**")
        df_edit = pd.DataFrame(st.session_state.ultima_multipla)
        edited_df = st.data_editor(df_edit[["Gioca", "Data", "Campionato", "Partita", "Esito", "Quota", "Tua Prob."]], column_config={"Gioca": st.column_config.CheckboxColumn("Gioca", default=True), "Quota": st.column_config.NumberColumn("Quota", min_value=1.01, max_value=50.0, step=0.01, format="%.2f")}, disabled=["Data", "Campionato", "Partita", "Esito", "Tua Prob."], hide_index=True, use_container_width=True)
        attive = edited_df[edited_df["Gioca"] == True]
        if len(attive) > 0:
            qt, pc, part_confermate = 1.0, 1.0, []
            for idx, row in attive.iterrows():
                qt *= float(row["Quota"])
                pc *= (float(df_edit.loc[idx, "p_num"]) / 100.0)
                part_confermate.append(df_edit.loc[idx].to_dict())
            pit = (1 / qt) * 100
            euro_m, perc_m = calcola_kelly(pc * 100, qt, budget)
            vinc_pot = round(euro_m * qt, 2)
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Quota Totale", f"{qt:.2f}", f"Prob. Quota: {pit:.1f}%")
            m2.metric("Tua Prob. Combinata", f"{pc*100:.1f}%", f"{pc*100-pit:+.1f}% vs Quota")
            m3.metric("Puntata Consigliata", f"{euro_m:.2f} €", f"{perc_m}% del budget")
            m4.metric("Vincita Potenziale", f"{vinc_pot:.2f} €", f"Netto: +{vinc_pot-euro_m:.2f} €")

            esiste, msg_dup = verifica_schedina_esistente([(x["casa"], x["trasf"], x["Esito"]) for x in part_confermate])
            if esiste:
                st.error(f"🚫 Attenzione: {msg_dup}!")

            if st.button("📌 Conferma Schedina (+1 Squadre e Salva per Verifica Auto)"):
                if esiste:
                    st.warning("Questa schedina è già presente nel tuo registro. Modifica almeno una partita prima di salvarla.")
                else:
                    dett_lista = []
                    for it in part_confermate:
                        kc = chiave_giocata(it["casa"], it["Esito"])
                        kt = chiave_giocata(it["trasf"], it["Esito"])
                        st.session_state.storico_squadre[kc] = st.session_state.storico_squadre.get(kc, 0) + 1
                        st.session_state.storico_squadre[kt] = st.session_state.storico_squadre.get(kt, 0) + 1
                        dett_lista.append(f"{it['code']}^{it['casa']}^{it['trasf']}^{it['Esito']}^{it['Data']}")
                    nomi_breve = ", ".join([f"{x['casa']}-{x['trasf']} ({x['Esito']})" for x in part_confermate])
                    st.session_state.registro_spese.append({
                        "Data": date.today(),
                        "Pagina": "Multipla Auto",
                        "Descrizione": f"[Multipla Auto] Q.{qt:.2f}: {nomi_breve}",
                        "Speso (€)": float(euro_m),
                        "Vinto (€)": 0.0,
                        "Potenziale (€)": float(vinc_pot),
                        "Stato": "⏳ In corso",
                        "Dettagli": "~".join(dett_lista)
                    })
                    salva_tutto_su_url()
                    st.session_state.ultima_multipla = []
                    st.rerun()
        else:
            st.warning("Spunta almeno una casella 'Gioca'.")
# FINE FILE
