import streamlit as st
import pandas as pd
from math import comb as nCr
from itertools import combinations
from datetime import datetime, timezone, timedelta, date
from motore import CAMPIONATI, norm, carica_dati, scarica_quote, calcola_prob, estrai_q, mostra_riepilogo_giocate, chiave_giocata, estrai_singole_gia_giocate, verifica_schedina_esistente, salva_tutto_su_url

def mostra_tab3(max_giocate_sq):
    mostra_riepilogo_giocate(max_giocate_sq)
    st.subheader("🏆 Giocate da Fare Non Ancora Fatte (Probabilità ≥ 60%)")
    st.caption("Esclude in automatico tutte le partite già giocate e le squadre che hanno raggiunto il limite massimo.")

    c1, c2 = st.columns(2)
    f_camp = c1.selectbox("Filtra Campionato", ["Tutti i Top 6", "Tutti i 15 Campionati"] + list(CAMPIONATI.keys()), key="t3_camp")
    f_merc = c2.selectbox("Filtra Mercato", ["Tutti i mercati", "Esito Finale (1X2)", "Over / Under 2.5", "Gol / NoGol"], key="t3_merc")

    c3, c4 = st.columns(2)
    giorni = c3.slider("Prossimi giorni", 1, 14, 6, key="t3_giorni")
    min_prob_t3 = c4.slider("Probabilità minima (%)", 60, 85, 60, 5, key="t3_min_prob")

    if st.button("⚡ Estrai Lista Giocate Inedite (≥ 60%)", type="primary", key="btn_t3_agg"):
        with st.spinner("Controllo schedine esistenti e calcolo probabilità ≥ 60%..."):
            righe, rem_u = [], "N/D"
            gia_giocate = estrai_singole_gia_giocate()
            for nc, inf in CAMPIONATI.items():
                if f_camp == "Tutti i Top 6" and not inf["top"]: continue
                elif f_camp not in ("Tutti i Top 6", "Tutti i 15 Campionati") and f_camp != nc: continue
                df = carica_dati(inf["code"])
                if len(df) < 10: continue
                sqs = df['HomeTeam'].unique()
                dati_o, rem = scarica_quote(inf["odds"])
                if str(rem).isdigit():
                    rem_u = rem
                    st.session_state.rem_api = rem
                for ev in dati_o:
                    try:
                        dt_it = datetime.fromisoformat(ev.get('commence_time', '').replace("Z", "+00:00")) + timedelta(hours=1)
                        if dt_it < datetime.now(timezone.utc) + timedelta(hours=1) or dt_it > datetime.now(timezone.utc) + timedelta(hours=1) + timedelta(days=giorni): continue
                        d_ora = dt_it.strftime("%d/%m %H:%M")
                    except: continue
                    ha, aa = ev.get('home_team', '').lower(), ev.get('away_team', '').lower()
                    cc = next((s for s in sqs if norm(s) in ha or ha in norm(s)), None)
                    tc = next((s for s in sqs if norm(s) in aa or aa in norm(s)), None)
                    if cc and tc and cc != tc:
                        res, qev = calcola_prob(df, cc, tc), estrai_q(ev)
                        scelte = [
                            ("Segno 1", res["1"], qev["1"]),
                            ("Segno X", res["X"], qev["X"]),
                            ("Segno 2", res["2"], qev["2"]),
                            ("Over 2.5", res["Over 2.5"], qev["Over 2.5"]),
                            ("Under 2.5", res["Under 2.5"], qev["Under 2.5"]),
                            ("Gol (GG)", res["Gol (GG)"], 0.0),
                            ("NoGol (NG)", res["NoGol (NG)"], 0.0)
                        ]
                        if f_merc == "Esito Finale (1X2)": scelte = scelte[:3]
                        elif f_merc == "Over / Under 2.5": scelte = scelte[3:5]
                        elif f_merc == "Gol / NoGol": scelte = scelte[5:]

                        for es_nome, prob_v, q_book in scelte:
                            if prob_v < min_prob_t3:
                                continue
                            # 1. Escludi se la giocata è già presente nel registro (in corso o vinta)
                            if (cc.lower(), tc.lower(), es_nome.lower()) in gia_giocate:
                                continue
                            # 2. Escludi se una delle due squadre ha raggiunto il limite massimo di giocate
                            usate_c = st.session_state.storico_squadre.get(chiave_giocata(cc, es_nome), 0)
                            usate_t = st.session_state.storico_squadre.get(chiave_giocata(tc, es_nome), 0)
                            if usate_c >= max_giocate_sq or usate_t >= max_giocate_sq:
                                continue

                            q_val = float(q_book) if q_book > 1.0 else 1.50
                            etichetta = f"[Prob {prob_v:.0f}% | @{q_val:.2f}] {cc} vs {tc} ({es_nome})"
                            righe.append({
                                "Etichetta": etichetta,
                                "Data": d_ora,
                                "Campionato": nc.split(" - ")[1],
                                "Partita": f"{cc} vs {tc}",
                                "Giocata da Fare": es_nome,
                                "Prob. (%)": round(prob_v, 1),
                                "Quota Book": f"{q_book:.2f}" if q_book > 1.0 else "N/D",
                                "Quota Num": q_val,
                                "Utilizzo": f"{max(usate_c, usate_t)}/{max_giocate_sq}",
                                "casa": cc,
                                "trasf": tc,
                                "code": inf["code"]
                            })
            righe.sort(key=lambda x: x["Prob. (%)"], reverse=True)
            st.session_state["top3_righe_60"] = righe
            st.session_state["top3_rem"] = rem_u

    if st.session_state.get("top3_righe_60") is not None:
        righe = st.session_state["top3_righe_60"]
        if righe:
            st.success(f"Lista Giocate da Fare Non Ancora Fatte: **{len(righe)} pronostici** con Probabilità ≥ {min_prob_t3}% | Crediti API: {st.session_state.get('top3_rem', 'N/D')}")
            df_vis = pd.DataFrame([{
                "Data": x["Data"],
                "Campionato": x["Campionato"],
                "Partita": x["Partita"],
                "Giocata da Fare": x["Giocata da Fare"],
                "Prob. (%)": x["Prob. (%)"],
                "Quota Book": x["Quota Book"],
                "Utilizzo Sq.": x["Utilizzo"]
            } for x in righe])
            st.dataframe(df_vis, hide_index=True, use_container_width=True)

            st.markdown("---")
            st.subheader("🎯 Vuoi farla a Sistema?")
            st.caption("Seleziona da 3 a 7 giocate inedite qui sotto per verificare quanti errori puoi sbagliare restando in vincita e qual è la quota senza errori.")

            mappa_t3 = {x["Etichetta"]: x for x in righe}
            opz_t3 = list(mappa_t3.keys())
            def_t3 = opz_t3[:4] if len(opz_t3) >= 4 else opz_t3
            sel_t3 = st.multiselect("Scegli le giocate da inserire nel sistema (da 3 a 7):", options=opz_t3, default=def_t3, key="multi_t3_sys")

            n_sel = len(sel_t3)
            if 3 <= n_sel <= 7:
                righe_sys = []
                for i_s, lbl in enumerate(sel_t3):
                    it = mappa_t3[lbl]
                    c_a, c_b = st.columns([3, 2])
                    c_a.markdown(f"**{i_s+1}. {it['Partita']}** ➡️ `{it['Giocata da Fare']}` *(Prob: {it['Prob. (%)']}% | {it['Data']})*")
                    q_mod = c_b.number_input("Quota Sisal:", min_value=1.01, max_value=50.0, value=float(it["Quota Num"]), step=0.05, format="%.2f", key=f"t3_qt_{i_s}_{it['casa']}")
                    righe_sys.append({
                        "casa": it["casa"], "trasf": it["trasf"], "code": it["code"],
                        "Esito": it["Giocata da Fare"], "Quota": float(q_mod), "Data": it["Data"]
                    })

                s1, s2 = st.columns(2)
                opz_err = [x for x in range(1, n_sel - 1)] if n_sel == 3 else [x for x in range(1, n_sel)]
                errori_amm = s1.selectbox("Errori ammessi nel sistema:", opz_err, index=0, format_func=lambda x: f"{x} errore ({n_sel - x} su {n_sel})", key="t3_err_sys")
                imp_col = s2.number_input("Puntata per colonna (€):", min_value=0.5, value=1.0, step=0.5, key="t3_imp_col")

                k_comb = n_sel - errori_amm
                combinazioni = [c for c in combinations(righe_sys, k_comb)]
                n_col = len(combinazioni)
                spesa_tot = round(n_col * imp_col, 2)

                quota_senza_errori = 1.0
                for m in righe_sys:
                    quota_senza_errori *= m["Quota"]

                vincite_col = []
                duplicati_trovati = []
                for comb in combinazioni:
                    qc = 1.0
                    for m in comb:
                        qc *= m["Quota"]
                    vincite_col.append(round(imp_col * qc, 2))
                    dup_c, msg_c = verifica_schedina_esistente([(m["casa"], m["trasf"], m["Esito"]) for m in comb])
                    if dup_c:
                        duplicati_trovati.append(msg_c)

                vinc_min_1col = min(vincite_col)
                vinc_tot_0err = round(sum(vincite_col), 2)
                diff_be = round(vinc_min_1col - spesa_tot, 2)

                max_err_in_vincita = -1
                for e_test in range(0, n_sel - 1):
                    k_test = n_sel - e_test
                    if k_test < k_comb:
                        break
                    col_vinte_test = nCr(k_test, k_comb)
                    incasso_garantito_test = col_vinte_test * vinc_min_1col
                    if incasso_garantito_test >= spesa_tot:
                        max_err_in_vincita = e_test

                m1, m2, m3, m4 = st.columns(4)
                m1.metric("Colonne & Spesa", f"{n_col} col.", f"{spesa_tot:.2f} € totali")
                m2.metric("Quota Senza Errori", f"{quota_senza_errori:.2f}", f"0 errori ({n_sel}/{n_sel})")
                m3.metric("Vincita 0 Errori", f"{vinc_tot_0err:.2f} €", f"{vinc_tot_0err - spesa_tot:+.2f} € netti")
                m4.metric(f"Vincita con {errori_amm} Err.", f"{vinc_min_1col:.2f} €", f"{diff_be:+.2f} € vs Spesa")

                if max_err_in_vincita >= 1:
                    st.success(f"✅ **In Vincita fino a {max_err_in_vincita} errore/i:** Con {max_err_in_vincita} errore incassi almeno **{vinc_min_1col:.2f} €** contro **{spesa_tot:.2f} €** spesi. Senza errori (Quota combinata **{quota_senza_errori:.2f}**) incassi **{vinc_tot_0err:.2f} €**!")
                elif max_err_in_vincita == 0:
                    st.warning(f"⚠️ **In Vincita solo con 0 errori:** Con {errori_amm} errore recuperi **{vinc_min_1col:.2f} €** su **{spesa_tot:.2f} €** spesi ({diff_be:+.2f} €). Senza errori (Quota combinata **{quota_senza_errori:.2f}**) incassi **{vinc_tot_0err:.2f} €**.")
                else:
                    st.error(f"🛑 **Quote troppo basse per questo sistema:** Anche con 0 errori l'incasso ({vinc_tot_0err:.2f} €) non copre la spesa ({spesa_tot:.2f} €). Aumenta le quote o riduci gli errori ammessi.")

                if duplicati_trovati:
                    st.warning(f"⚠️ Attenzione: {len(duplicati_trovati)} colonna/e risultano già presenti nel registro!")

                with st.expander(f"📄 Dettaglio delle {n_col} Colonne da giocare su Sisal", expanded=False):
                    for i_c, comb in enumerate(combinazioni, 1):
                        qc = 1.0
                        txt_ev = []
                        for m in comb:
                            qc *= m["Quota"]
                            txt_ev.append(f"**{m['casa']}-{m['trasf']}** ({m['Esito']} @ {m['Quota']:.2f})")
                        vc = round(imp_col * qc, 2)
                        st.markdown(f"**Colonna #{i_c}** (Quota {qc:.2f} ➡️ **{vc:.2f} €**): " + " + ".join(txt_ev))

                if st.button(f"📌 Salva Sistema ({n_col} Colonne) nel Registro", type="primary", disabled=bool(duplicati_trovati), key="btn_save_t3_sys"):
                    for i_c, comb in enumerate(combinazioni, 1):
                        qc = 1.0
                        dett_c, nomi_c = [], []
                        for m in comb:
                            qc *= m["Quota"]
                            dett_c.append(f"{m['code']}^{m['casa']}^{m['trasf']}^{m['Esito']}^{m['Data']}")
                            nomi_c.append(f"{m['casa']}-{m['trasf']} ({m['Esito']})")
                        st.session_state.registro_spese.append({
                            "Data": date.today(),
                            "Pagina": f"Sistema Top60 {k_comb}/{n_sel}",
                            "Descrizione": f"[Sistema Top60 {k_comb}/{n_sel} Col.{i_c}] Q.{qc:.2f}: {', '.join(nomi_c)}",
                            "Speso (€)": float(imp_col),
                            "Vinto (€)": 0.0,
                            "Potenziale (€)": round(imp_col * qc, 2),
                            "Stato": "⏳ In corso",
                            "Dettagli": "~".join(dett_c)
                        })
                    salva_tutto_su_url()
                    st.session_state["top3_righe_60"] = None
                    st.success(f"Salvato il sistema da {n_col} colonne nel registro!")
                    st.rerun()
            elif n_sel > 0:
                st.info("Seleziona da 3 a 7 partite per sviluppare il sistema.")
        else:
            st.info(f"Nessuna giocata inedita trovata con Probabilità ≥ {min_prob_t3}% nei filtri selezionati.")
