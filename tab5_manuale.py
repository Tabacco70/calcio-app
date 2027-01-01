import streamlit as st
from datetime import datetime, timezone, timedelta, date, time
from motore import CAMPIONATI, norm, carica_dati, scarica_quote, estrai_q, mostra_riepilogo_giocate, salva_tutto_su_url, chiave_giocata, verifica_schedina_esistente

def _mappa_partite_man(dati_o, sqs):
    partite = []
    ora_adesso = datetime.now(timezone.utc) + timedelta(hours=1)
    for ev in dati_o:
        try:
            dt_it = datetime.fromisoformat(ev.get('commence_time', '').replace("Z", "+00:00")) + timedelta(hours=1)
            if dt_it < ora_adesso:
                continue
        except:
            continue
        ha, aa = ev.get('home_team', '').lower(), ev.get('away_team', '').lower()
        cc = next((s for s in sqs if norm(s) in ha or ha in norm(s)), None)
        tc = next((s for s in sqs if norm(s) in aa or aa in norm(s)), None)
        if cc and tc and cc != tc:
            partite.append((cc, tc, ev))
    return partite

def mostra_tab5(max_giocate_sq):
    mostra_riepilogo_giocate(max_giocate_sq)
    st.subheader("✍️ Inserisci Schedina Giocata Manualmente")
    st.caption("Se data, ora e quota non vengono trovate in automatico, puoi inserirle tu liberamente.")

    if "eventi_manuali" not in st.session_state:
        st.session_state.eventi_manuali = []

    with st.container(border=True):
        st.markdown("**➕ Aggiungi una partita alla schedina**")
        camp_sel = st.selectbox("Campionato:", list(CAMPIONATI.keys()), key="man_camp")
        inf_c = CAMPIONATI[camp_sel]
        code_sel = inf_c["code"]
        df_c = carica_dati(code_sel)
        squadre_disp = sorted(df_c['HomeTeam'].unique().tolist()) if not df_c.empty else []

        dati_o, rem = scarica_quote(inf_c["odds"])
        if str(rem).isdigit():
            st.session_state.rem_api = rem

        partite_disp = _mappa_partite_man(dati_o, squadre_disp) if squadre_disp else []

        c1, c2 = st.columns(2)
        if squadre_disp:
            def_c_idx = 0
            def_t_idx = min(1, len(squadre_disp) - 1)
            if partite_disp:
                prima_c, prima_t, _ = partite_disp[0]
                if prima_c in squadre_disp and prima_t in squadre_disp:
                    def_c_idx = squadre_disp.index(prima_c)
                    def_t_idx = squadre_disp.index(prima_t)

            sq_casa = c1.selectbox("Squadra Casa:", squadre_disp, index=def_c_idx, key=f"man_c_{code_sel}")

            avv_trovata = next((t_p for c_p, t_p, _ in partite_disp if c_p == sq_casa), None)
            if avv_trovata and avv_trovata in squadre_disp:
                def_t_idx = squadre_disp.index(avv_trovata)

            sq_trasf = c2.selectbox("Squadra Ospite:", squadre_disp, index=def_t_idx, key=f"man_t_{code_sel}_{sq_casa}")
        else:
            sq_casa = c1.text_input("Squadra Casa:", key="man_c_txt")
            sq_trasf = c2.text_input("Squadra Ospite:", key="man_t_txt")

        dt_trovato = None
        qb_man = {"1": 1.80, "X": 3.20, "2": 2.50, "Over 2.5": 1.85, "Under 2.5": 1.85, "Gol (GG)": 1.80, "NoGol (NG)": 1.80}
        for c_p, t_p, ev in partite_disp:
            if c_p == sq_casa and t_p == sq_trasf:
                q_estratte = estrai_q(ev)
                for k_q in ("1", "X", "2", "Over 2.5", "Under 2.5"):
                    if q_estratte.get(k_q, 0.0) > 1.0:
                        qb_man[k_q] = q_estratte[k_q]
                try:
                    dt_trovato = datetime.fromisoformat(ev.get('commence_time', '').replace("Z", "+00:00")) + timedelta(hours=1)
                except:
                    pass
                break

        dt_default = dt_trovato.date() if dt_trovato else (datetime.now(timezone.utc) + timedelta(hours=1)).date()
        ora_default = dt_trovato.time().replace(second=0, microsecond=0) if dt_trovato else time(15, 0)

        if dt_trovato:
            st.caption(f"✅ Orario trovato in automatico: `{dt_trovato.strftime('%d/%m %H:%M')}` (puoi modificarlo sotto)")
        else:
            st.caption("⚠️ Orario non trovato nei feed: seleziona Data e Ora della partita qui sotto")

        dt_col1, dt_col2 = st.columns(2)
        data_m_in = dt_col1.date_input("Data partita:", value=dt_default, key=f"man_dt_{code_sel}_{sq_casa}_{sq_trasf}")
        ora_m_in = dt_col2.time_input("Ora inizio:", value=ora_default, step=900, key=f"man_tm_{code_sel}_{sq_casa}_{sq_trasf}")
        ora_finale_str = f"{data_m_in.strftime('%d/%m')} {ora_m_in.strftime('%H:%M')}"

        c3, c4 = st.columns(2)
        esito_sel = c3.selectbox("Esito giocato:", ("Segno 1", "Segno X", "Segno 2", "Over 2.5", "Under 2.5", "Gol (GG)", "NoGol (NG)"), key=f"man_es_{code_sel}_{sq_casa}_{sq_trasf}")
        chiave_q_es = esito_sel.replace("Segno ", "") if esito_sel.startswith("Segno ") else esito_sel
        q_default_man = float(qb_man.get(chiave_q_es, 1.80))
        quota_ev = c4.number_input("Quota evento:", min_value=1.01, value=q_default_man, step=0.05, format="%.2f", key=f"man_q_{code_sel}_{sq_casa}_{sq_trasf}_{esito_sel}")

        if st.button("➕ Aggiungi Partita alla Lista", key="btn_add_man"):
            if sq_casa and sq_trasf and sq_casa != sq_trasf:
                st.session_state.eventi_manuali.append({
                    "code": code_sel,
                    "camp": camp_sel.split(" - ")[1],
                    "casa": sq_casa,
                    "trasf": sq_trasf,
                    "esito": esito_sel,
                    "quota": float(quota_ev),
                    "ora": ora_finale_str
                })
                st.rerun()
            else:
                st.warning("Seleziona due squadre diverse.")

    if st.session_state.eventi_manuali:
        st.markdown("### 📋 Partite nella Schedina Manuale")
        q_tot_man = 1.0
        for idx, ev in enumerate(st.session_state.eventi_manuali):
            q_tot_man *= ev["quota"]
            col_txt, col_del = st.columns([5, 1])
            ora_txt = f"🕒 `{ev['ora']}` | " if ev.get("ora") else ""
            col_txt.markdown(f"**{idx+1}.** {ora_txt}**{ev['casa']} vs {ev['trasf']}** ({ev['camp']}) ➡️ `{ev['esito']}` @ **{ev['quota']:.2f}**")
            if col_del.button("❌", key=f"del_man_{idx}"):
                st.session_state.eventi_manuali.pop(idx)
                st.rerun()

        st.markdown("---")
        m1, m2 = st.columns(2)
        imp_man = m1.number_input("Importo giocato (€):", min_value=0.5, value=5.0, step=0.5, key="man_imp")
        molt_man = m2.number_input("Moltiplicatore finale Sisal (incluso bonus):", min_value=1.01, value=round(q_tot_man, 2), step=0.05, format="%.2f", key="man_molt")
        vinc_man = round(imp_man * molt_man, 2)
        st.info(f"🎯 Vincita Potenziale: **{vinc_man:.2f} €** (Moltiplicatore: **{molt_man:.2f}**)")

        dup_man, msg_dup_man = verifica_schedina_esistente([(e["casa"], e["trasf"], e["esito"]) for e in st.session_state.eventi_manuali])
        if dup_man:
            st.warning(f"⚠️ {msg_dup_man}")

        if st.button("📌 Salva Schedina Manuale nel Registro", type="primary", disabled=dup_man, key="btn_save_man"):
            dett_list, nomi_list = [], []
            for e in st.session_state.eventi_manuali:
                kc, kt = chiave_giocata(e["casa"], e["esito"]), chiave_giocata(e["trasf"], e["esito"])
                st.session_state.storico_squadre[kc] = st.session_state.storico_squadre.get(kc, 0) + 1
                st.session_state.storico_squadre[kt] = st.session_state.storico_squadre.get(kt, 0) + 1
                dett_list.append(f"{e['code']}^{e['casa']}^{e['trasf']}^{e['esito']}^{e.get('ora', '')}")
                nomi_list.append(f"{e['casa']}-{e['trasf']} ({e['esito']})")

            st.session_state.registro_spese.append({
                "Data": date.today(),
                "Pagina": "Manuale",
                "Descrizione": f"[Schedina Manuale] Multipla ({len(st.session_state.eventi_manuali)}) Q.{molt_man:.2f}: {', '.join(nomi_list)}",
                "Speso (€)": float(imp_man),
                "Vinto (€)": 0.0,
                "Potenziale (€)": float(vinc_man),
                "Stato": "⏳ In corso",
                "Dettagli": "~".join(dett_list)
            })
            salva_tutto_su_url()
            st.session_state.eventi_manuali = []
            st.success("Schedina manuale salvata!")
            st.rerun()
