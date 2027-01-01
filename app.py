import streamlit as st
import pandas as pd
from collections import Counter
from itertools import combinations
from datetime import datetime, timezone, timedelta, date
from motore import CAMPIONATI, norm, carica_dati, scarica_quote, calcola_prob, estrai_q, carica_da_url, carica_spese_da_url, salva_tutto_su_url, chiave_giocata, estrai_singole_gia_giocate, get_lista_chiavi_api, verifica_crediti_gratuiti
from sidebar import mostra_sidebar
from tab1_sisal import mostra_tab1
from tab2_multipla import mostra_tab2
from tab3_top import mostra_tab3
from tab4_spese import mostra_tab4
from tab5_manuale import mostra_tab5

st.set_page_config(page_title="Analisi Calcio & Value Bet", page_icon="⚽", layout="wide")

if "storico_squadre" not in st.session_state: st.session_state.storico_squadre = carica_da_url()
if "registro_spese" not in st.session_state: st.session_state.registro_spese = carica_spese_da_url()
if "ultima_multipla" not in st.session_state: st.session_state.ultima_multipla = []
if "rem_api" not in st.session_state or not str(st.session_state.rem_api).isdigit():
    st.session_state.rem_api = verifica_crediti_gratuiti()

st.title("⚽ Analisi Calcio & Value Bet")
budget, max_giocate_sq = mostra_sidebar()

tot_speso_c = sum(float(r.get("Speso (€)", 0.0)) for r in st.session_state.registro_spese)
tot_vinto_c = sum(float(r.get("Vinto (€)", 0.0)) for r in st.session_state.registro_spese)
budget_attuale = round(budget - tot_speso_c + tot_vinto_c, 2)
in_corso_cnt = sum(1 for r in st.session_state.registro_spese if r.get("Stato") == "⏳ In corso")
rem_str = str(st.session_state.get("rem_api", "N/D"))
semaforo = "🟢" if rem_str.isdigit() and int(rem_str) > 100 else ("🟡" if rem_str.isdigit() and int(rem_str) > 30 else ("🔴" if rem_str.isdigit() else "⚪"))
idx_k_vis = int(st.session_state.get("api_key_idx", 0)) + 1
tot_k_vis = len(get_lista_chiavi_api())

c_top1, c_top2, c_top3, c_top4 = st.columns(4)
c_top1.metric("💰 Budget Attuale", f"{budget_attuale:.2f} €", f"{tot_vinto_c - tot_speso_c:+.2f} €")
c_top2.metric("⏳ Schedine in Corso", f"{in_corso_cnt}")
c_top3.metric("🔑 Chiave API Attiva", f"#{idx_k_vis} di {tot_k_vis}")
with c_top4:
    st.metric(f"{semaforo} Crediti API", rem_str)
    if st.button("🔄 Aggiorna Crediti", key="btn_refresh_crediti"):
        nuovo_rem = verifica_crediti_gratuiti()
        st.session_state.rem_api = nuovo_rem
        salva_tutto_su_url()
        st.rerun()

tab_crea, tab_verifica, tab_mano, tab_bilancio = st.tabs([
    "🎯 Crea Giocata",
    "🔍 Verifica & Top",
    "✍️ Aggiungi a Mano",
    "💶 Bilancio & Live"
])

with tab_verifica:
    st.caption("Consulta i pronostici più solidi dei prossimi giorni oppure analizza una singola partita.")
    modo_ver = st.radio("Cosa vuoi fare?", ("🏆 Top Pronostici del Giorno", "🔎 Analizza Partita Singola"), horizontal=True, key="modo_tab_ver")
    st.markdown("---")
    if modo_ver.startswith("🏆"):
        mostra_tab3(max_giocate_sq)
    else:
        mostra_tab1(budget, max_giocate_sq)

with tab_mano:
    st.caption("Registra una schedina giocata fuori dall'app con data e ora automatiche o manuali.")
    mostra_tab5(max_giocate_sq)

with tab_bilancio:
    mostra_tab4()
with tab_crea:
    modo_crea = st.radio("Scegli il tipo di giocata:", ("🎯 Sistema a Correzione d'Errore (es. 3 su 4)", "🤖 Multipla Automatica"), horizontal=True, key="modo_tab_crea")
    st.markdown("---")

    if modo_crea.startswith("🤖"):
        mostra_tab2(budget, max_giocate_sq)
    else:
        st.caption("Seleziona solo i campionati che ti interessano per risparmiare crediti API e sviluppare un sistema protetto.")
        max_g_sys = max_giocate_sq if type(max_giocate_sq) is int else 3
        dati_sys = {}
        if st.session_state.registro_spese:
            gruppi_sistemi = []
            gruppo_corrente = set()
            for r in st.session_state.registro_spese:
                desc_r = str(r.get("Descrizione", ""))
                if desc_r.startswith("[Sistema"):
                    if "Col.1]" in desc_r and gruppo_corrente:
                        gruppi_sistemi.append(gruppo_corrente)
                        gruppo_corrente = set()
                    if r.get("Stato") != "❌ PERSA":
                        dett = str(r.get("Dettagli", "")).strip()
                        for ev in dett.split("~"):
                            parti = ev.split("^")
                            if len(parti) >= 4:
                                gruppo_corrente.add((parti[1].strip(), parti[2].strip(), parti[3].strip()))
                else:
                    if gruppo_corrente:
                        gruppi_sistemi.append(gruppo_corrente)
                        gruppo_corrente = set()
            if gruppo_corrente:
                gruppi_sistemi.append(gruppo_corrente)

            for grp in gruppi_sistemi:
                for c_s, t_s, e_s in grp:
                    kc, kt = chiave_giocata(c_s, e_s), chiave_giocata(t_s, e_s)
                    dati_sys[kc] = dati_sys.get(kc, 0) + 1
                    dati_sys[kt] = dati_sys.get(kt, 0) + 1

        attivi_sys = {k: v for k, v in dati_sys.items() if v > 0}
        with st.expander(f"📋 Squadre & Esiti giocati nei SISTEMI ({len(attivi_sys)} voci)", expanded=False):
            if not attivi_sys:
                st.caption("Nessuna giocata registrata finora nei sistemi.")
            else:
                ordinati = sorted(attivi_sys.items(), key=lambda x: x[1], reverse=True)
                righe_st = []
                for pos, (k, v) in enumerate(ordinati, 1):
                    med = "🥇 " if pos == 1 else ("🥈 " if pos == 2 else ("🥉 " if pos == 3 else f"{pos}. "))
                    righe_st.append({"Squadra (Esito)": f"{med}{k}", "Volte": f"{v}/{max_g_sys}", "Stato": "🛑 BLOCCATA" if v >= max_g_sys else "✅ Disponibile"})
                st.dataframe(pd.DataFrame(righe_st), hide_index=True, use_container_width=True)

        profilo_rischio = st.radio(
            "Modalità di rischio:",
            ("🟢 Prudente (Prob. 65%+, Quota 1.50-1.85)", "🟡 Equilibrato Consigliato (Prob. 60%+, Quota 1.70-2.20)", "🔴 Quota Alta (Prob. 50%+, Quota 2.10-3.20)"),
            index=1,
            horizontal=True
        )

        if profilo_rischio.startswith("🟢"):
            def_p, def_ev, def_q1, def_q2 = 65, 3, 1.50, 1.85
        elif profilo_rischio.startswith("🔴"):
            def_p, def_ev, def_q1, def_q2 = 50, 5, 2.10, 3.20
        else:
            def_p, def_ev, def_q1, def_q2 = 60, 5, 1.70, 2.20

        top_camps = [k for k, v in CAMPIONATI.items() if v["top"]]
        camp_selezionati = st.multiselect(
            "Campionati da analizzare (meno campionati = meno crediti API consumati):",
            options=list(CAMPIONATI.keys()),
            default=top_camps,
            key="sys_multi_camp"
        )

        oggi_s = (datetime.now(timezone.utc) + timedelta(hours=1)).date()
        sc1, sc2 = st.columns(2)
        d_da_s = sc1.date_input("Dal giorno", value=oggi_s, key="sys_da")
        d_a_s = sc2.date_input("Al giorno", value=oggi_s + timedelta(days=7), key="sys_a")

        with st.expander("⚙️ Impostazioni avanzate (modifica soglie manualmente)", expanded=False):
            sf1, sf2 = st.columns(2)
            min_prob_s = sf1.slider("Probabilità Minima Tua (%)", 40, 85, def_p, 5, key=f"sys_prob_{def_p}")
            min_ev_s = sf2.slider("Vantaggio Minimo (EV %)", 0, 25, def_ev, 1, key=f"sys_ev_{def_ev}")
            sc4, sc5 = st.columns(2)
            q_min_s = sc4.number_input("Quota Minima", min_value=1.10, value=def_q1, step=0.05, key=f"sys_qmin_{def_q1}")
            q_max_s = sc5.number_input("Quota Massima", min_value=1.40, value=def_q2, step=0.05, key=f"sys_qmax_{def_q2}")

        if st.button(f"🔍 Cerca Pronostici ({len(camp_selezionati)} campionati)", type="primary", key="btn_cerca_vb"):
            if not camp_selezionati:
                st.warning("Seleziona almeno un campionato.")
            else:
                with st.spinner("Analisi probabilità e quote..."):
                    lista_vb, rem_u = [], "N/D"
                    gia_giocate = estrai_singole_gia_giocate()
                    for nc in camp_selezionati:
                        inf = CAMPIONATI[nc]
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
                                if dt_it < datetime.now(timezone.utc) + timedelta(hours=1) or not (d_da_s <= dt_it.date() <= d_a_s): continue
                                d_ora = dt_it.strftime("%d/%m %H:%M")
                            except: continue
                            ha, aa = ev.get('home_team', '').lower(), ev.get('away_team', '').lower()
                            cc = next((s for s in sqs if norm(s) in ha or ha in norm(s)), None)
                            tc = next((s for s in sqs if norm(s) in aa or aa in norm(s)), None)
                            if cc and tc and cc != tc:
                                res, qev = calcola_prob(df, cc, tc), estrai_q(ev)
                                for sg in ("1", "X", "2", "Over 2.5", "Under 2.5"):
                                    esito_lbl = f"Segno {sg}" if sg in ("1", "X", "2") else sg
                                    if (cc.lower(), tc.lower(), esito_lbl.lower()) in gia_giocate: continue
                                    if dati_sys.get(chiave_giocata(cc, esito_lbl), 0) >= max_g_sys: continue
                                    if dati_sys.get(chiave_giocata(tc, esito_lbl), 0) >= max_g_sys: continue
                                    q, p = qev[sg], res[sg]
                                    if q_min_s <= q <= q_max_s and p >= min_prob_s:
                                        ev_val = ((p / 100.0) * q - 1.0) * 100.0
                                        if ev_val >= min_ev_s:
                                            etichetta = f"[Prob {p:.0f}% | @{q:.2f}] {cc} vs {tc} ({esito_lbl} | EV +{ev_val:.1f}%)"
                                            lista_vb.append({
                                                "Etichetta": etichetta, "Partita": f"{cc} vs {tc}", "Esito": esito_lbl,
                                                "Quota": float(q), "Vantaggio": f"+{ev_val:.1f}%", "Tua Prob.": f"{p:.1f}%",
                                                "Campionato": nc.split(" - ")[1], "Data": d_ora, "casa": cc, "trasf": tc,
                                                "code": inf["code"], "p_num": p, "ev_num": ev_val
                                            })
                    lista_vb.sort(key=lambda x: x["p_num"], reverse=True)
                    st.session_state["lista_vb_sys"] = lista_vb
                    st.session_state["rem_sys"] = rem_u
        if st.session_state.get("lista_vb_sys"):
            lista_v = st.session_state["lista_vb_sys"]
            st.success(f"Trovati {len(lista_v)} pronostici ordinati per Probabilità % | Crediti API: {st.session_state.get('rem_sys', 'N/D')}")

            mappa_vb = {item["Etichetta"]: item for item in lista_v}
            opzioni_vb = [k for k in mappa_vb.keys()]
            default_sel = opzioni_vb[:4] if len(opzioni_vb) >= 4 else opzioni_vb

            st.markdown("### 1. Seleziona le Partite per il Sistema (Consigliate: 4)")
            selezionate_lbl = st.multiselect("Tocca per aggiungere o rimuovere partite (da 3 a 7):", options=opzioni_vb, default=default_sel, key="multi_vb_sys")

            n_sel = len(selezionate_lbl)
            if 3 <= n_sel <= 7:
                orari_scelti = [mappa_vb[lbl]["Data"] for lbl in selezionate_lbl if mappa_vb[lbl].get("Data")]
                conteggio_orari = Counter(orari_scelti)
                for orario_dup, qta_dup in conteggio_orari.items():
                    if qta_dup >= 3:
                        st.warning(f"⚠️ **Attenzione Orari Ravvicinati:** {qta_dup} partite su {n_sel} iniziano tutte alle **`{orario_dup}`**. Valuta di sostituirne una per distribuire il rischio su fasce orarie diverse.")

                st.markdown("### 2. Modifica Quote Sisal ed Esiti Selezionati")
                righe_scelte = []
                opz_esiti = ("Segno 1", "Segno X", "Segno 2", "Over 2.5", "Under 2.5", "Gol (GG)", "NoGol (NG)")

                for i_s, lbl in enumerate(selezionate_lbl):
                    item = mappa_vb[lbl]
                    with st.container(border=True):
                        st.markdown(f"**{i_s+1}. {item['Partita']}** ({item['Campionato']} - {item['Data']} | Prob: **{item['Tua Prob.']}**)")
                        col_es, col_qt = st.columns(2)
                        idx_e = opz_esiti.index(item["Esito"]) if item["Esito"] in opz_esiti else 0
                        es_mod = col_es.selectbox("Esito:", opz_esiti, index=idx_e, key=f"sys_es_{i_s}_{item['casa']}")
                        qt_mod = col_qt.number_input("Quota Sisal:", min_value=1.01, max_value=50.0, value=float(item["Quota"]), step=0.05, format="%.2f", key=f"sys_qt_{i_s}_{item['casa']}")
                        righe_scelte.append({"casa": item["casa"], "trasf": item["trasf"], "code": item["code"], "Esito": es_mod, "Quota": float(qt_mod), "Data": item["Data"]})

                q_media_sel = round(sum(x["Quota"] for x in righe_scelte) / n_sel, 2)
                st.markdown(f"### 3. Sviluppo Sistema (Quota media selezionata: **`{q_media_sel:.2f}`**)")
                s_col1, s_col2 = st.columns(2)
                opz_err = [x for x in range(1, n_sel - 1)] if n_sel == 3 else [x for x in range(1, n_sel)]
                errori_ammessi = s_col1.selectbox("Errori ammessi:", opz_err, index=0, format_func=lambda x: f"{x} errore ({n_sel - x} su {n_sel})", key="err_sys")
                imp_colonna = s_col2.number_input("Puntata per colonna (€):", min_value=0.5, value=1.0, step=0.5, key="imp_col_sys")

                k_comb = n_sel - errori_ammessi
                combinazioni = [c for c in combinations(righe_scelte, k_comb)]
                n_colonne = len(combinazioni)
                spesa_totale = round(n_colonne * imp_colonna, 2)

                vincite_colonne, quote_colonne = [], []
                for comb in combinazioni:
                    q_c = 1.0
                    for m in comb: q_c *= m["Quota"]
                    quote_colonne.append(q_c)
                    vincite_colonne.append(round(imp_colonna * q_c, 2))

                vinc_min, vinc_max = min(vincite_colonne), round(sum(vincite_colonne), 2)
                quota_col_min = min(quote_colonne)
                diff_breakeven = round(vinc_min - spesa_totale, 2)
                q_media_necessaria = round(n_colonne ** (1.0 / k_comb), 2)

                m1, m2, m3, m4 = st.columns(4)
                m1.metric("Colonne", f"{n_colonne}", f"{k_comb} su {n_sel}")
                m2.metric("Spesa Totale", f"{spesa_totale:.2f} €", f"{imp_colonna:.2f} € / col.")
                m3.metric("Vincita Min (1 col.)", f"{vinc_min:.2f} €", f"{diff_breakeven:+.2f} € vs Spesa")
                m4.metric("Vincita Max", f"{vinc_max:.2f} €", "0 errori")

                if vinc_min >= spesa_totale:
                    st.success(f"✅ SISTEMA PROTETTO (Break-Even Garantito): Anche indovinando 1 colonna (Quota min. {quota_col_min:.2f} >= {n_colonne}), ripaghi {spesa_totale:.2f} € con utile minimo +{diff_breakeven:.2f} €.")
                else:
                    st.warning(f"⚠️ COPERTURA INSUFFICIENTE: Con 1 colonna vincente incassi {vinc_min:.2f} € contro {spesa_totale:.2f} € spesi (perdita {diff_breakeven:.2f} €). Serve quota colonna >= {n_colonne:.2f} (media {q_media_necessaria:.2f} a partita).")

                with st.expander(f"📄 Visualizza le {n_colonne} Colonne da giocare su Sisal", expanded=True):
                    for i_c, comb in enumerate(combinazioni, 1):
                        q_c = 1.0
                        testo_ev = []
                        for m in comb:
                            q_c *= m["Quota"]
                            testo_ev.append(f"**{m['casa']}-{m['trasf']}** ({m['Esito']} @ {m['Quota']:.2f})")
                        v_c = round(imp_colonna * q_c, 2)
                        esito_cop = "✅ Ripaga" if v_c >= spesa_totale else "⚠️ Sotto spesa"
                        st.markdown(f"**Colonna #{i_c}** (Quota {q_c:.2f} ➡️ **{v_c:.2f} €** - {esito_cop}): " + " + ".join(testo_ev))

                if st.button(f"📌 Salva tutte le {n_colonne} Colonne nel Registro", type="primary", key="btn_salva_sys"):
                    for i_c, comb in enumerate(combinazioni, 1):
                        q_c = 1.0
                        dett_c, nomi_c = [], []
                        for m in comb:
                            q_c *= m["Quota"]
                            dett_c.append(f"{m['code']}^{m['casa']}^{m['trasf']}^{m['Esito']}^{m['Data']}")
                            nomi_c.append(f"{m['casa']}-{m['trasf']} ({m['Esito']})")
                        st.session_state.registro_spese.append({
                            "Data": date.today(), "Pagina": f"Sistema {k_comb}/{n_sel}",
                            "Descrizione": f"[Sistema {k_comb}/{n_sel} Col.{i_c}] Q.{q_c:.2f}: {', '.join(nomi_c)}",
                            "Speso (€)": float(imp_colonna), "Vinto (€)": 0.0,
                            "Potenziale (€)": round(imp_colonna * q_c, 2), "Stato": "⏳ In corso", "Dettagli": "~".join(dett_c)
                        })
                    salva_tutto_su_url()
                    st.session_state["lista_vb_sys"] = []
                    st.success(f"Salvate tutte le {n_colonne} colonne del sistema!")
                    st.rerun()
            elif n_sel > 0:
                st.info("Seleziona da 3 a 7 partite nel menu sopra per sviluppare il sistema.")
