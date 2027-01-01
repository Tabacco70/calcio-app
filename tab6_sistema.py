import streamlit as st
import pandas as pd
from itertools import combinations
from datetime import datetime, timezone, timedelta, date
from motore import CAMPIONATI, norm, carica_dati, scarica_quote, calcola_prob, estrai_q, salva_tutto_su_url, chiave_giocata, estrai_singole_gia_giocate

def mostra_tab6(max_giocate_sq):
    if not isinstance(st.session_state.get("storico_sistemi"), dict):
        st.session_state.storico_sistemi = {}

    attivi_sys = {k: v for k, v in st.session_state.storico_sistemi.items() if isinstance(v, (int, float)) and v > 0}
    with st.expander(f"📋 Squadre & Esiti giocati nei SISTEMI ({len(attivi_sys)} voci)", expanded=False):
        if not attivi_sys:
            st.caption("Nessuna giocata registrata finora nei sistemi.")
        else:
            ordinati = sorted(attivi_sys.items(), key=lambda x: x[1], reverse=True)
            righe_st = list()
            for pos, (k, v) in enumerate(ordinati, 1):
                medaglia = "🥇 " if pos == 1 else ("🥈 " if pos == 2 else ("🥉 " if pos == 3 else f"{pos}. "))
                righe_st.append({"Squadra (Esito)": f"{medaglia}{k}", "Volte": f"{v}/{max_giocate_sq}", "Stato": "🛑 BLOCCATA" if v >= max_giocate_sq else "✅ Disponibile"})
            st.dataframe(pd.DataFrame(righe_st), hide_index=True, use_container_width=True)

    st.subheader("🎯 Quote Vantaggiose (Value Bet) & Sistema 3 su 4")
    st.caption("Configurato per sistemi 3 su 4 (1 errore) con quote vicine a 1.80: basta indovinare 3 partite su 4 per ripagare il sistema.")

    oggi = (datetime.now(timezone.utc) + timedelta(hours=1)).date()
    c1, c2, c3 = st.columns(3)
    d_da = c1.date_input("Dal giorno", value=oggi, key="sys_da")
    d_a = c2.date_input("Al giorno", value=oggi + timedelta(days=7), key="sys_a")
    min_ev = c3.slider("Vantaggio Minimo (EV %)", 1, 30, 5, 1)

    c4, c5 = st.columns(2)
    q_min = c4.number_input("Quota Minima (consigliata 1.70)", min_value=1.10, value=1.70, step=0.05, key="sys_qmin")
    q_max = c5.number_input("Quota Massima (consigliata 2.20)", min_value=1.50, value=2.20, step=0.10, key="sys_qmax")
    solo_top_sys = st.checkbox("Scansiona solo Top 6 Campionati (risparmia crediti API)", value=True, key="sys_top")

    if st.button("🔍 Cerca Quote Vantaggiose (~1.80)", type="primary", key="btn_cerca_vb"):
        with st.spinner("Ricerca migliori quote intorno a 1.80..."):
            lista_vb, rem_u = list(), "N/D"
            gia_giocate = estrai_singole_gia_giocate()
            for nc, inf in CAMPIONATI.items():
                if solo_top_sys and not inf["top"]: continue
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
                        for sg in ("1", "X", "2", "Over 2.5", "Under 2.5"):
                            esito_lbl = f"Segno {sg}" if sg in ("1", "X", "2") else sg
                            if (cc.lower(), tc.lower(), esito_lbl.lower()) in gia_giocate: continue
                            if st.session_state.storico_sistemi.get(chiave_giocata(cc, esito_lbl), 0) >= max_giocate_sq: continue
                            if st.session_state.storico_sistemi.get(chiave_giocata(tc, esito_lbl), 0) >= max_giocate_sq: continue
                            q, p = qev[sg], res[sg]
                            if q_min <= q <= q_max:
                                ev_val = ((p / 100.0) * q - 1.0) * 100.0
                                if ev_val >= min_ev:
                                    etichetta = f"{cc} vs {tc} | {esito_lbl} (@{q:.2f} | EV +{ev_val:.1f}%)"
                                    lista_vb.append({
                                        "Etichetta": etichetta,
                                        "Partita": f"{cc} vs {tc}",
                                        "Esito": esito_lbl,
                                        "Quota": float(q),
                                        "Vantaggio": f"+{ev_val:.1f}%",
                                        "Tua Prob.": f"{p:.1f}%",
                                        "Campionato": nc.split(" - ")[1],
                                        "Data": d_ora,
                                        "casa": cc,
                                        "trasf": tc,
                                        "code": inf["code"],
                                        "ev_num": ev_val
                                    })
            lista_vb.sort(key=lambda x: x["ev_num"], reverse=True)
            st.session_state["lista_vb_sys"] = lista_vb
            st.session_state["rem_sys"] = rem_u
    if st.session_state.get("lista_vb_sys"):
        lista_v = st.session_state["lista_vb_sys"]
        st.success(f"Trovate {len(lista_v)} Value Bet | Crediti API: {st.session_state.get('rem_sys', 'N/D')}")

        with st.expander("📊 Vedi tabella completa risultati trovati", expanded=False):
            df_vis = pd.DataFrame(lista_v)
            st.dataframe(df_vis[["Partita", "Esito", "Quota", "Vantaggio", "Tua Prob.", "Campionato", "Data"]], hide_index=True, use_container_width=True)

        mappa_vb = {item["Etichetta"]: item for item in lista_v}
        opzioni_vb = list(mappa_vb.keys())
        default_sel = opzioni_vb[:4] if len(opzioni_vb) >= 4 else opzioni_vb

        st.markdown("### 1️⃣ Seleziona le Partite per il Sistema (Consigliate: 4)")
        selezionate_lbl = st.multiselect(
            "Tocca per aggiungere o rimuovere partite (da 3 a 7):",
            options=opzioni_vb,
            default=default_sel,
            key="multi_vb_sys"
        )

        n_sel = len(selezionate_lbl)
        if 3 <= n_sel <= 7:
            st.markdown("### 2️⃣ Modifica Quote Sisal ed Esiti Selezionati")
            righe_scelte = list()
            opz_esiti = ("Segno 1", "Segno X", "Segno 2", "Over 2.5", "Under 2.5", "Gol (GG)", "NoGol (NG)")

            for i_s, lbl in enumerate(selezionate_lbl):
                item = mappa_vb[lbl]
                with st.container(border=True):
                    st.markdown(f"**{i_s+1}. {item['Partita']}** (`{item['Campionato']}` — 🕒 `{item['Data']}` | Tua Prob: `{item['Tua Prob.']}`)")
                    col_es, col_qt = st.columns(2)
                    idx_e = opz_esiti.index(item["Esito"]) if item["Esito"] in opz_esiti else 0
                    es_mod = col_es.selectbox("Esito:", opz_esiti, index=idx_e, key=f"sys_es_{i_s}_{item['casa']}")
                    qt_mod = col_qt.number_input("Quota Sisal:", min_value=1.01, max_value=50.0, value=float(item["Quota"]), step=0.05, format="%.2f", key=f"sys_qt_{i_s}_{item['casa']}")
                    righe_scelte.append({
                        "casa": item["casa"],
                        "trasf": item["trasf"],
                        "code": item["code"],
                        "Esito": es_mod,
                        "Quota": float(qt_mod),
                        "Data": item["Data"]
                    })

            q_media_sel = round(sum(x["Quota"] for x in righe_scelte) / n_sel, 2)
            st.markdown(f"### 3️⃣ Sviluppo Sistema (Quota media selezionata: **`{q_media_sel:.2f}`**)")
            s_col1, s_col2 = st.columns(2)
            opz_err = list(range(1, n_sel - 1)) if n_sel == 3 else list(range(1, n_sel))
            errori_ammessi = s_col1.selectbox("Errori ammessi:", opz_err, index=0, format_func=lambda x: f"{x} {'errore' if x == 1 else 'errori'} ({n_sel - x} su {n_sel})", key="err_sys")
            imp_colonna = s_col2.number_input("Puntata per colonna (€):", min_value=0.5, value=1.0, step=0.5, key="imp_col_sys")

            k_comb = n_sel - errori_ammessi
            combinazioni = list(combinations(righe_scelte, k_comb))
            n_colonne = len(combinazioni)
            spesa_totale = round(n_colonne * imp_colonna, 2)

            vincite_colonne = list()
            quote_colonne = list()
            for comb in combinazioni:
                q_c = 1.0
                for m in comb:
                    q_c *= m["Quota"]
                quote_colonne.append(q_c)
                vincite_colonne.append(round(imp_colonna * q_c, 2))

            vinc_min = min(vincite_colonne)
            vinc_max = round(sum(vincite_colonne), 2)
            quota_col_min = min(quote_colonne)
            diff_breakeven = round(vinc_min - spesa_totale, 2)
            q_media_necessaria = round(n_colonne ** (1.0 / k_comb), 2)

            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Colonne", f"{n_colonne}", f"{k_comb} su {n_sel}")
            m2.metric("Spesa Totale", f"{spesa_totale:.2f} €", f"{imp_colonna:.2f} € / col.")
            m3.metric("Vincita Min (1 col.)", f"{vinc_min:.2f} €", f"{diff_breakeven:+.2f} € vs Spesa")
            m4.metric("Vincita Max", f"{vinc_max:.2f} €", "0 errori")

            if vinc_min >= spesa_totale:
                st.success(f"✅ **SISTEMA PROTETTO (Break-Even Garantito):** Anche indovinando una sola colonna (Quota min. `{quota_col_min:.2f}` >= `{n_colonne}` colonne), ripaghi tutta la spesa di **{spesa_totale:.2f} €** con un utile minimo di **+{diff_breakeven:.2f} €**!")
            else:
                st.warning(f"⚠️ **COPERTURA INSUFFICIENTE:** Con 1 sola colonna vincente incassi **{vinc_min:.2f} €** contro **{spesa_totale:.2f} €** spesi (perdita **{diff_breakeven:.2f} €**). Serve una quota colonna di almeno **`{n_colonne:.2f}`** (quota media **`{q_media_necessaria:.2f}`** a partita).")

            with st.expander(f"📄 Visualizza le {n_colonne} Colonne da giocare su Sisal", expanded=True):
                for i_c, comb in enumerate(combinazioni, 1):
                    q_c = 1.0
                    testo_ev = list()
                    for m in comb:
                        q_c *= m["Quota"]
                        testo_ev.append(f"**{m['casa']}-{m['trasf']}** (`{m['Esito']}` @ {m['Quota']:.2f})")
                    v_c = round(imp_colonna * q_c, 2)
                    esito_cop = "✅ Ripaga" if v_c >= spesa_totale else "⚠️ Sotto spesa"
                    st.markdown(f"**Colonna #{i_c}** (Quota `{q_c:.2f}` ➡️ **{v_c:.2f} €** — {esito_cop}): " + " + ".join(testo_ev))

            if st.button(f"📌 Salva tutte le {n_colonne} Colonne nel Registro (Verifica Auto)", type="primary", key="btn_salva_sys"):
                for m in righe_scelte:
                    kc = chiave_giocata(m["casa"], m["Esito"])
                    kt = chiave_giocata(m["trasf"], m["Esito"])
                    st.session_state.storico_sistemi[kc] = st.session_state.storico_sistemi.get(kc, 0) + 1
                    st.session_state.storico_sistemi[kt] = st.session_state.storico_sistemi.get(kt, 0) + 1

                for i_c, comb in enumerate(combinazioni, 1):
                    q_c = 1.0
                    dett_c, nomi_c = list(), list()
                    for m in comb:
                        q_c *= m["Quota"]
                        dett_c.append(f"{m['code']}^{m['casa']}^{m['trasf']}^{m['Esito']}^{m['Data']}")
                        nomi_c.append(f"{m['casa']}-{m['trasf']} ({m['Esito']})")
                    st.session_state.registro_spese.append({
                        "Data": date.today(),
                        "Pagina": f"Sistema {k_comb}/{n_sel}",
                        "Descrizione": f"[Sistema {k_comb}/{n_sel} Col.{i_c}] Q.{q_c:.2f}: {', '.join(nomi_c)}",
                        "Speso (€)": float(imp_colonna),
                        "Vinto (€)": 0.0,
                        "Potenziale (€)": round(imp_colonna * q_c, 2),
                        "Stato": "⏳ In corso",
                        "Dettagli": "~".join(dett_c)
                    })
                salva_tutto_su_url()
                st.session_state["lista_vb_sys"] = list()
                st.success(f"Salvate tutte le {n_colonne} colonne del sistema!")
                st.rerun()
        elif n_sel > 0:
            st.info("Seleziona da **3 a 7 partite** nel menu sopra per sviluppare il sistema.")
