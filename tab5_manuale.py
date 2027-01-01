import streamlit as st
from datetime import datetime, timezone, timedelta, date
from motore import CAMPIONATI, norm, carica_dati, scarica_quote, mostra_riepilogo_giocate, salva_tutto_su_url, chiave_giocata, verifica_schedina_esistente

def _trova_data_ora_partita(code_camp, casa, trasf):
    key_odds = next((v["odds"] for v in CAMPIONATI.values() if v["code"] == code_camp), None)
    if not key_odds:
        return ""
    dati_o, _ = scarica_quote(key_odds)
    nc, nt = norm(casa), norm(trasf)
    for ev in dati_o:
        ha, aa = ev.get('home_team', '').lower(), ev.get('away_team', '').lower()
        if (nc in ha or ha in nc) and (nt in aa or aa in nt):
            try:
                dt_it = datetime.fromisoformat(ev.get('commence_time', '').replace("Z", "+00:00")) + timedelta(hours=1)
                return dt_it.strftime("%d/%m %H:%M")
            except:
                pass
    return ""

def mostra_tab5(max_giocate_sq):
    mostra_riepilogo_giocate(max_giocate_sq)
    st.subheader("✍️ Inserisci Schedina Giocata Manualmente")
    st.caption("Seleziona campionati e squadre per la verifica automatica dei risultati e il conteggio giocate.")

    if "eventi_manuali" not in st.session_state:
        st.session_state.eventi_manuali = list()

    with st.container(border=True):
        st.markdown("**➕ Aggiungi una partita alla schedina**")
        camp_sel = st.selectbox("Campionato:", list(CAMPIONATI.keys()), key="man_camp")
        code_sel = CAMPIONATI[camp_sel]["code"]
        df_c = carica_dati(code_sel)
        squadre_disp = sorted(df_c['HomeTeam'].unique().tolist()) if not df_c.empty else list()

        c1, c2 = st.columns(2)
        if squadre_disp:
            sq_casa = c1.selectbox("Squadra Casa:", squadre_disp, index=0, key="man_c")
            sq_trasf = c2.selectbox("Squadra Ospite:", squadre_disp, index=min(1, len(squadre_disp)-1), key="man_t")
        else:
            sq_casa = c1.text_input("Squadra Casa:", key="man_c_txt")
            sq_trasf = c2.text_input("Squadra Ospite:", key="man_t_txt")

        c3, c4 = st.columns(2)
        esito_sel = c3.selectbox("Esito giocato:", ("Segno 1", "Segno X", "Segno 2", "Over 2.5", "Under 2.5", "Gol (GG)", "NoGol (NG)"), key="man_es")
        quota_ev = c4.number_input("Quota evento:", min_value=1.01, value=1.80, step=0.05, format="%.2f", key="man_q")

        if st.button("➕ Aggiungi Partita alla Lista", key="btn_add_man"):
            if sq_casa and sq_trasf and sq_casa != sq_trasf:
                ora_auto = _trova_data_ora_partita(code_sel, sq_casa, sq_trasf)
                st.session_state.eventi_manuali.append({
                    "code": code_sel,
                    "camp": camp_sel.split(" - ")[1],
                    "casa": sq_casa,
                    "trasf": sq_trasf,
                    "esito": esito_sel,
                    "quota": float(quota_ev),
                    "ora": ora_auto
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
            dett_list, nomi_list = list(), list()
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
            st.session_state.eventi_manuali = list()
            st.success("Schedina manuale salvata!")
            st.rerun()
