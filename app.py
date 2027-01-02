import streamlit as st
import pandas as pd
from collections import Counter
from itertools import combinations
from datetime import datetime, timezone, timedelta, date
from motore import CAMPIONATI, norm, carica_dati, scarica_quote, calcola_prob, calcola_kelly, estrai_q, carica_da_url, carica_spese_da_url, salva_tutto_su_url, chiave_giocata, estrai_singole_gia_giocate, get_lista_chiavi_api, verifica_crediti_gratuiti, verifica_schedina_esistente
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
c_top1.metric("💰 Saldo Attuale", f"{budget_attuale:.2f} €", f"{tot_vinto_c - tot_speso_c:+.2f} €")
c_top2.metric("⏳ Schedine in Corso", f"{in_corso_cnt}")
c_top3.metric("🔑 Chiave API Attiva", f"#{idx_k_vis} di {tot_k_vis}")
with c_top4:
    st.metric(f"{semaforo} Crediti API Totali", rem_str)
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
    st.subheader("🎯 Estrazione Automatica Giocate Non Ancora Fatte")
    st.caption("Estrae in automatico tutte le partite inedite divise per livello (🟢 Prudente, 🟡 Equilibrato, 🔴 Quota Alta) senza mai mischiarle.")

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

    top_camps = [k for k, v in CAMPIONATI.items() if v["top"]]
    camp_selezionati = st.multiselect(
        "Campionati da analizzare (1 credito API per campionato):",
        options=list(CAMPIONATI.keys()),
        default=top_camps,
        key="sys_multi_camp"
    )

    oggi_s = (datetime.now(timezone.utc) + timedelta(hours=1)).date()
    sc1, sc2 = st.columns(2)
    d_da_s = sc1.date_input("Dal giorno", value=oggi_s, key="sys_da")
    d_a_s = sc2.date_input("Al giorno", value=oggi_s + timedelta(days=7), key="sys_a")

    if st.button("⚡ Estrai Tutte le Giocate Non Ancora Fatte (Tutti e 3 i Profili)", type="primary", key="btn_estrai_all3"):
        if not camp_selezionati:
            st.warning("Seleziona almeno un campionato.")
        else:
            with st.spinner("Estrazione automatica su 🟢 Prudente, 🟡 Equilibrato e 🔴 Quota Alta..."):
                lista_all3, rem_u = [], "N/D"
                gia_giocate = estrai_singole_gia_giocate()
                partite_viste = set()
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
                                chiave_u = (cc.lower(), tc.lower(), esito_lbl.lower())
                                if chiave_u in gia_giocate or chiave_u in partite_viste: continue
                                if st.session_state.storico_squadre.get(chiave_giocata(cc, esito_lbl), 0) >= max_g_sys: continue
                                if st.session_state.storico_squadre.get(chiave_giocata(tc, esito_lbl), 0) >= max_g_sys: continue
                                if dati_sys.get(chiave_giocata(cc, esito_lbl), 0) >= max_g_sys: continue
                                if dati_sys.get(chiave_giocata(tc, esito_lbl), 0) >= max_g_sys: continue

                                q, p = qev[sg], res[sg]
                                ev_val = ((p / 100.0) * q - 1.0) * 100.0
                                profilo_tag = None
                                if 1.40 <= q <= 1.85 and p >= 65 and ev_val >= 2:
                                    profilo_tag = "🟢 Prudente"
                                elif 1.70 <= q <= 2.20 and p >= 60 and ev_val >= 4:
                                    profilo_tag = "🟡 Equilibrato"
                                elif 2.10 <= q <= 3.30 and p >= 50 and ev_val >= 5:
                                    profilo_tag = "🔴 Quota Alta"

                                if profilo_tag:
                                    partite_viste.add(chiave_u)
                                    lista_all3.append({
                                        "Profilo": profilo_tag, "Partita": f"{cc} vs {tc}", "Esito": esito_lbl,
                                        "Quota": float(q), "Vantaggio": f"+{ev_val:.1f}%", "Tua Prob.": f"{p:.1f}%",
                                        "Campionato": nc.split(" - ")[1], "Data": d_ora, "casa": cc, "trasf": tc,
                                        "code": inf["code"], "p_num": p, "ev_num": ev_val
                                    })
                lista_all3.sort(key=lambda x: x["p_num"], reverse=True)
                st.session_state["lista_all3_giocate"] = lista_all3
                st.session_state["rem_sys"] = rem_u
    if st.session_state.get("lista_all3_giocate"):
        lista_v = st.session_state["lista_all3_giocate"]
        cnt_v = sum(1 for x in lista_v if x["Profilo"] == "🟢 Prudente")
        cnt_g = sum(1 for x in lista_v if x["Profilo"] == "🟡 Equilibrato")
        cnt_r = sum(1 for x in lista_v if x["Profilo"] == "🔴 Quota Alta")
        st.success(f"Trovate {len(lista_v)} giocate inedite: 🟢 {cnt_v} Prudente | 🟡 {cnt_g} Equilibrato | 🔴 {cnt_r} Quota Alta")

        filtro_prof = st.radio(
            "Filtra lista partite:",
            (f"🌈 Tutti e 3 ({len(lista_v)})", f"🟢 Prudente ({cnt_v})", f"🟡 Equilibrato ({cnt_g})", f"🔴 Quota Alta ({cnt_r})"),
            horizontal=True,
            key="rad_filtro_all3"
        )

        st.markdown("### 1. Lista Partite Estratte (Modifica Quote Sisal ed Esiti)")
        opz_esiti = ("Segno 1", "Segno X", "Segno 2", "Over 2.5", "Under 2.5", "Gol (GG)", "NoGol (NG)")
        righe_attive = []

        for i_s, item in enumerate(lista_v):
            visibile = filtro_prof.startswith("🌈") or item["Profilo"] == filtro_prof.split(" (")[0]
            if not visibile:
                continue
            with st.container(border=True):
                c_chk, c_tit = st.columns([1, 4])
                includi = c_chk.checkbox("Usa", value=True, key=f"inc_a3_{i_s}")
                c_tit.markdown(f"**{i_s+1}. {item['Partita']}** ({item['Profilo']} | {item['Campionato']} - 🕒 `{item['Data']}` | Prob: **{item['Tua Prob.']}**)")
                col_es, col_qt = st.columns(2)
                idx_e = opz_esiti.index(item["Esito"]) if item["Esito"] in opz_esiti else 0
                es_mod = col_es.selectbox("Esito:", opz_esiti, index=idx_e, key=f"a3_es_{i_s}")
                qt_mod = col_qt.number_input("Quota Sisal:", min_value=1.01, max_value=50.0, value=float(item["Quota"]), step=0.05, format="%.2f", key=f"a3_qt_{i_s}")
                if includi:
                    righe_attive.append({
                        "Profilo": item["Profilo"], "casa": item["casa"], "trasf": item["trasf"],
                        "code": item["code"], "Esito": es_mod, "Quota": float(qt_mod),
                        "Data": item["Data"], "Prob": item["p_num"]
                    })

        if righe_attive:
            st.markdown("---")
            st.markdown("### 2. Sviluppo Separato per Livello (Mai Mischiati)")
            sviluppo_modo = st.radio("Scegli il formato di sviluppo:", ("🎯 Sistema a Correzione d'Errore (es. 3 su 4)", "🤖 Multipla Automatica"), horizontal=True, key="rad_sviluppo_a3")
            livelli_ordinati = ("🟢 Prudente", "🟡 Equilibrato", "🔴 Quota Alta")
            for idx_liv, liv_nome in enumerate(livelli_ordinati):
                righe_liv = [x for x in righe_attive if x["Profilo"] == liv_nome]
                if not righe_liv:
                    continue

                with st.expander(f"{liv_nome} — {len(righe_liv)} partite disponibili", expanded=True):
                    if sviluppo_modo.startswith("🤖"):
                        if len(righe_liv) < 2:
                            st.info(f"Servono almeno 2 partite nel livello {liv_nome} per generare combinazioni.")
                        else:
                            max_m = min(6, len(righe_liv))
                            k_mult = st.slider(f"Quante partite per ogni schedina ({liv_nome}):", 2, max_m, min(3, max_m), key=f"sl_m_{idx_liv}") if max_m > 2 else 2
                            partite_usate_m = righe_liv[:8]
                            tutte_comb_m = [c for c in combinations(partite_usate_m, k_mult)]
                            st.info(f"Generate **tutte le {len(tutte_comb_m)} schedine possibili** (combinazioni da {k_mult} su {len(partite_usate_m)} partite):")

                            imp_unico_m = st.number_input(f"Importo per ogni schedina {liv_nome} (€):", min_value=0.5, value=1.0, step=0.5, key=f"imp_un_m_{idx_liv}")
                            spesa_tot_comb = round(len(tutte_comb_m) * imp_unico_m, 2)
                            vincite_c_m = []
                            for c in tutte_comb_m:
                                q_tmp = 1.0
                                for x in c:
                                    q_tmp *= x["Quota"]
                                vincite_c_m.append(round(imp_unico_m * q_tmp, 2))
                            vinc_min_comb = min(vincite_c_m)
                            vinc_max_comb = round(sum(vincite_c_m), 2)
                            st.caption(f"💶 Spesa totale per giocarle tutte: **{spesa_tot_comb:.2f} €** | 🎯 Vincita con 1 schedina: **{vinc_min_comb:.2f} €** | 🏆 Vincita se escono tutte: **{vinc_max_comb:.2f} €**")

                            if st.button(f"📌 Salva Tutte le {len(tutte_comb_m)} Schedine ({liv_nome}) nel Registro", type="primary", key=f"save_all_m_{idx_liv}"):
                                salvate_cnt = 0
                                partite_contate = set()
                                for idx_b, sc_mult in enumerate(tutte_comb_m, 1):
                                    dup_m, _ = verifica_schedina_esistente([(m["casa"], m["trasf"], m["Esito"]) for m in sc_mult])
                                    if dup_m:
                                        continue
                                    qt_m = 1.0
                                    dett_l, nomi_l = [], []
                                    for m in sc_mult:
                                        qt_m *= m["Quota"]
                                        partite_contate.add((m["casa"], m["trasf"], m["Esito"]))
                                        dett_l.append(f"{m['code']}^{m['casa']}^{m['trasf']}^{m['Esito']}^{m['Data']}")
                                        nomi_l.append(f"{m['casa']}-{m['trasf']} ({m['Esito']})")
                                    st.session_state.registro_spese.append({
                                        "Data": date.today(), "Pagina": f"Comb. {liv_nome} {k_mult}/{len(partite_usate_m)}",
                                        "Descrizione": f"[Sistema {liv_nome} {k_mult}/{len(partite_usate_m)} Col.{idx_b}] Q.{qt_m:.2f}: {', '.join(nomi_l)}",
                                        "Speso (€)": float(imp_unico_m), "Vinto (€)": 0.0,
                                        "Potenziale (€)": round(imp_unico_m * qt_m, 2), "Stato": "⏳ In corso", "Dettagli": "~".join(dett_l)
                                    })
                                    salvate_cnt += 1

                                for c_u, t_u, es_u in partite_contate:
                                    kc, kt = chiave_giocata(c_u, es_u), chiave_giocata(t_u, es_u)
                                    st.session_state.storico_squadre[kc] = st.session_state.storico_squadre.get(kc, 0) + 1
                                    st.session_state.storico_squadre[kt] = st.session_state.storico_squadre.get(kt, 0) + 1

                                salva_tutto_su_url()
                                st.success(f"Salvate {salvate_cnt} schedine nel registro (contate 1 sola volta per squadra)!")
                                st.rerun()

                            for idx_b, sc_mult in enumerate(tutte_comb_m, 1):
                                qt_m = 1.0
                                testo_ev = []
                                for m in sc_mult:
                                    qt_m *= m["Quota"]
                                    testo_ev.append(f"**{m['casa']}-{m['trasf']}** ({m['Esito']} @ {m['Quota']:.2f})")
                                v_m = round(imp_unico_m * qt_m, 2)
                                st.markdown(f"**Schedina #{idx_b}** (Quota **{qt_m:.2f}** ➡️ **{v_m:.2f} €**): " + " + ".join(testo_ev))
                    else:
                        if len(righe_liv) < 3:
                            st.info(f"Servono almeno 3 partite nel livello {liv_nome} per sviluppare un Sistema Integrale.")
                        else:
                            sc_sys = righe_liv[:8]
                            n_cur = len(sc_sys)
                            st.markdown(f"#### 🎯 Sistema Integrale su tutte le {n_cur} partite ({liv_nome})")
                            s_col1, s_col2 = st.columns(2)
                            opz_err = [x for x in range(1, n_cur - 1)] if n_cur == 3 else [x for x in range(1, n_cur)]
                            errori_ammessi = s_col1.selectbox("Errori ammessi su tutte le partite:", opz_err, index=0, format_func=lambda x: f"{x} errore ({n_cur - x} su {n_cur})", key=f"err_s_{idx_liv}")
                            imp_colonna = s_col2.number_input("Puntata per colonna (€):", min_value=0.5, value=1.0, step=0.5, key=f"imp_s_{idx_liv}")

                            k_comb = n_cur - errori_ammessi
                            combinazioni = [c for c in combinations(sc_sys, k_comb)]
                            n_colonne = len(combinazioni)
                            spesa_totale = round(n_colonne * imp_colonna, 2)

                            vincite_colonne = []
                            for comb in combinazioni:
                                q_c = 1.0
                                for m in comb:
                                    q_c *= m["Quota"]
                                vincite_colonne.append(round(imp_colonna * q_c, 2))

                            vinc_min, vinc_max = min(vincite_colonne), round(sum(vincite_colonne), 2)
                            diff_breakeven = round(vinc_min - spesa_totale, 2)

                            m1, m2, m3, m4 = st.columns(4)
                            m1.metric("Tutte le Colonne", f"{n_colonne}", f"{k_comb} su {n_cur}")
                            m2.metric("Spesa Totale", f"{spesa_totale:.2f} €", f"{imp_colonna:.2f} € / col.")
                            m3.metric("Vincita Min (1 col.)", f"{vinc_min:.2f} €", f"{diff_breakeven:+.2f} € vs Spesa")
                            m4.metric("Vincita Max (0 err.)", f"{vinc_max:.2f} €", "Tutte prese")

                            for i_c, comb in enumerate(combinazioni, 1):
                                q_c = 1.0
                                testo_ev = []
                                for m in comb:
                                    q_c *= m["Quota"]
                                    testo_ev.append(f"**{m['casa']}-{m['trasf']}** ({m['Esito']} @ {m['Quota']:.2f})")
                                v_c = round(imp_colonna * q_c, 2)
                                esito_cop = "✅ Ripaga" if v_c >= spesa_totale else "⚠️ Sotto spesa"
                                st.markdown(f"**Colonna #{i_c}** (Quota {q_c:.2f} ➡️ **{v_c:.2f} €** - {esito_cop}): " + " + ".join(testo_ev))

                            if st.button(f"📌 Salva Tutte le {n_colonne} Colonne ({liv_nome}) nel Registro", type="primary", key=f"save_s_{idx_liv}"):
                                partite_contate_sys = set()
                                for i_c, comb in enumerate(combinazioni, 1):
                                    q_c = 1.0
                                    dett_c, nomi_c = [], []
                                    for m in comb:
                                        q_c *= m["Quota"]
                                        partite_contate_sys.add((m["casa"], m["trasf"], m["Esito"]))
                                        dett_c.append(f"{m['code']}^{m['casa']}^{m['trasf']}^{m['Esito']}^{m['Data']}")
                                        nomi_c.append(f"{m['casa']}-{m['trasf']} ({m['Esito']})")
                                    st.session_state.registro_spese.append({
                                        "Data": date.today(), "Pagina": f"Sistema {liv_nome} {k_comb}/{n_cur}",
                                        "Descrizione": f"[Sistema {liv_nome} {k_comb}/{n_cur} Col.{i_c}] Q.{q_c:.2f}: {', '.join(nomi_c)}",
                                        "Speso (€)": float(imp_colonna), "Vinto (€)": 0.0,
                                        "Potenziale (€)": round(imp_colonna * q_c, 2), "Stato": "⏳ In corso", "Dettagli": "~".join(dett_c)
                                    })

                                for c_u, t_u, es_u in partite_contate_sys:
                                    kc, kt = chiave_giocata(c_u, es_u), chiave_giocata(t_u, es_u)
                                    st.session_state.storico_squadre[kc] = st.session_state.storico_squadre.get(kc, 0) + 1
                                    st.session_state.storico_squadre[kt] = st.session_state.storico_squadre.get(kt, 0) + 1
