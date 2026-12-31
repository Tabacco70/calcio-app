import streamlit as st
import pandas as pd
from datetime import datetime, timezone, timedelta, date
from motore import CAMPIONATI, norm, carica_dati, scarica_quote, calcola_prob, estrai_q, mostra_riepilogo_giocate, salva_tutto_su_url, chiave_giocata, estrai_singole_gia_giocate, verifica_schedina_esistente

def mostra_tab3(max_giocate_sq):
    mostra_riepilogo_giocate(max_giocate_sq)
    st.subheader("🏆 Migliori Pronostici dei Maggiori Campionati Europei")
    top_camps = {k: v for k, v in CAMPIONATI.items() if v["top"]}
    f1, f2, f3 = st.columns(3)
    filtro_camp = f1.selectbox("Filtra Campionato", ["Tutti i Top 6"] + list(top_camps.keys()))
    filtro_merc = f2.selectbox("Filtra Mercato", ["Tutti i mercati", "Solo 1X2", "Solo Over/Under 2.5", "Solo Gol/NoGol"])
    giorni_avanti = f3.slider("Prossimi giorni", 1, 14, 7)
    escludi_giocate_top = st.checkbox("Nascondi pronostici già presenti nelle schedine salvate", value=True)

    if st.button("📊 Mostra Migliori Pronostici Top Campionati", type="primary"):
        with st.spinner("Elaborazione classifiche..."):
            oggi_dt = datetime.now(timezone.utc) + timedelta(hours=1)
            limite_dt = oggi_dt + timedelta(days=giorni_avanti)
            lista_pronostici, rem_u = [], "N/D"
            gia_giocate = estrai_singole_gia_giocate() if escludi_giocate_top else set()
            for nc, inf in top_camps.items():
                if filtro_camp != "Tutti i Top 6" and nc != filtro_camp: continue
                df = carica_dati(inf["code"])
                if len(df) < 10: continue
                sqs = df['HomeTeam'].unique()
                dati_o, rem = scarica_quote(inf["odds"])
                if str(rem).isdigit(): rem_u = rem
                for ev in dati_o:
                    try:
                        dt_it = datetime.fromisoformat(ev.get('commence_time', '').replace("Z", "+00:00")) + timedelta(hours=1)
                        if not (oggi_dt <= dt_it <= limite_dt): continue
                        d_ora = dt_it.strftime("%d/%m %H:%M")
                    except Exception: continue
                    ha, aa = ev.get('home_team', '').lower(), ev.get('away_team', '').lower()
                    cc = next((s for s in sqs if norm(s) in ha or ha in norm(s)), None)
                    tc = next((s for s in sqs if norm(s) in aa or aa in norm(s)), None)
                    if cc and tc and cc != tc:
                        res, qev = calcola_prob(df, cc, tc), estrai_q(ev)
                        if filtro_merc == "Solo 1X2": mercati_ok = ["1", "X", "2"]
                        elif filtro_merc == "Solo Over/Under 2.5": mercati_ok = ["Over 2.5", "Under 2.5"]
                        elif filtro_merc == "Solo Gol/NoGol": mercati_ok = ["Gol (GG)", "NoGol (NG)"]
                        else: mercati_ok = ["1", "X", "2", "Over 2.5", "Under 2.5", "Gol (GG)", "NoGol (NG)"]
                        
                        mercati_disp = []
                        for m in mercati_ok:
                            es_lbl = f"Segno {m}" if m in ["1", "X", "2"] else m
                            if (cc.lower(), tc.lower(), es_lbl.lower()) in gia_giocate:
                                continue
                            if st.session_state.storico_squadre.get(chiave_giocata(cc, es_lbl), 0) < max_giocate_sq and st.session_state.storico_squadre.get(chiave_giocata(tc, es_lbl), 0) < max_giocate_sq:
                                mercati_disp.append(m)
                        if not mercati_disp: continue
                        
                        miglior_sg = max(mercati_disp, key=lambda m: res[m])
                        prob_max, q_book = res[miglior_sg], qev[miglior_sg]
                        q_eff = float(q_book) if q_book > 1.0 else round(100.0 / prob_max, 2)
                        ev_val = ((prob_max / 100.0) * q_book - 1) * 100 if q_book > 1.0 else 0.0
                        esito_txt = f"Segno {miglior_sg}" if miglior_sg in ["1", "X", "2"] else miglior_sg
                        gc = st.session_state.storico_squadre.get(chiave_giocata(cc, esito_txt), 0)
                        gt = st.session_state.storico_squadre.get(chiave_giocata(tc, esito_txt), 0)
                        lista_pronostici.append({"Gioca": False, "Partita": f"{cc} vs {tc}", "Pronostico": esito_txt, "Quota": q_eff, "Prob.": f"{prob_max:.1f}%", "Giocate": f"{gc}/{max_giocate_sq} - {gt}/{max_giocate_sq}", "Campionato": nc.split(" - ")[1], "Data": d_ora, "EV": f"{ev_val:+.1f}%" if q_book > 1.0 else "-", "casa": cc, "trasf": tc, "code": inf["code"], "p_ord": prob_max})
            lista_pronostici.sort(key=lambda x: x["p_ord"], reverse=True)
            st.session_state["pronostici_top"] = lista_pronostici
            st.session_state["rem_top"] = rem_u

    if st.session_state.get("pronostici_top"):
        lista_p = st.session_state["pronostici_top"]
        st.success(f"Trovati {len(lista_p)} pronostici | Crediti API: {st.session_state.get('rem_top', 'N/D')}")
        st.caption("👈 Spunta la casella 'Gioca' a sinistra sulle partite che vuoi giocare e modifica la 'Quota' se diversa su Sisal:")
        df_top = pd.DataFrame(lista_p)
        edited_top = st.data_editor(df_top[["Gioca", "Partita", "Pronostico", "Quota", "Prob.", "Giocate", "Campionato", "Data", "EV"]], column_config={"Gioca": st.column_config.CheckboxColumn("Gioca", default=False), "Quota": st.column_config.NumberColumn("Quota", min_value=1.01, max_value=50.0, step=0.01, format="%.2f")}, disabled=["Partita", "Pronostico", "Prob.", "Giocate", "Campionato", "Data", "EV"], hide_index=True, use_container_width=True, key="editor_top")
        sel_top = edited_top[edited_top["Gioca"] == True]
        if len(sel_top) > 0:
            q_tot_top = 1.0
            dett_top, nomi_top, sq_da_agg = [], [], []
            for idx, row in sel_top.iterrows():
                q_tot_top *= float(row["Quota"])
                c_n, t_n = df_top.loc[idx, "casa"], df_top.loc[idx, "trasf"]
                cd_n, es_n, dt_n = df_top.loc[idx, "code"], row["Pronostico"], row["Data"]
                dett_top.append(f"{cd_n}^{c_n}^{t_n}^{es_n}^{dt_n}")
                nomi_top.append(f"{c_n}-{t_n} ({es_n})")
                sq_da_agg.append((c_n, t_n, es_n))
            st.markdown("---")
            esiste_t, msg_dup_t = verifica_schedina_esistente(sq_da_agg)
            if esiste_t:
                st.error(f"🚫 Attenzione: {msg_dup_t}!")

            gt1, gt2, gt3 = st.columns([1.2, 1.2, 1.6])
            imp_top = gt1.number_input("Importo Giocata (€):", min_value=0.5, value=5.0, step=1.0, key="imp_top")
            vinc_pot_top = round(imp_top * q_tot_top, 2)
            gt2.metric("Quota Totale", f"{q_tot_top:.2f}", f"Vincita: {vinc_pot_top:.2f} €")
            if gt3.button("📌 Conferma e Salva per Verifica Auto", type="primary", key="btn_salva_top"):
                if esiste_t:
                    st.warning("Schedina già presente in archivio! Aggiungi o togli una partita prima di salvare.")
                else:
                    for c_n, t_n, es_n in sq_da_agg:
                        kc = chiave_giocata(c_n, es_n)
                        kt = chiave_giocata(t_n, es_n)
                        st.session_state.storico_squadre[kc] = st.session_state.storico_squadre.get(kc, 0) + 1
                        st.session_state.storico_squadre[kt] = st.session_state.storico_squadre.get(kt, 0) + 1
                    tipo_g = "Singola" if len(sel_top) == 1 else f"Multipla ({len(sel_top)})"
                    st.session_state.registro_spese.append({
                        "Data": date.today(),
                        "Pagina": "Top Pronostici",
                        "Descrizione": f"[Top Pronostici] {tipo_g} Q.{q_tot_top:.2f}: {', '.join(nomi_top)}",
                        "Speso (€)": float(imp_top),
                        "Vinto (€)": 0.0,
                        "Potenziale (€)": float(vinc_pot_top),
                        "Stato": "⏳ In corso",
                        "Dettagli": "~".join(dett_top)
                    })
                    salva_tutto_su_url()
                    st.session_state["pronostici_top"] = []
                    st.rerun()
        else:
            st.info("Spunta almeno una casella 'Gioca' a sinistra della tabella per inserire l'importo e salvare.")
# FINE FILE
