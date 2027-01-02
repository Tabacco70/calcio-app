import streamlit as st
import pandas as pd
from itertools import combinations
from datetime import datetime, timezone, timedelta, date
from config import CAMPIONATI, PROFILI, MAX_PARTITE_SISTEMA
from motore import (
    norm, carica_dati, scarica_quote, calcola_prob, estrai_q,
    salva_tutto_su_url, chiave_giocata, estrai_singole_gia_giocate,
    verifica_schedina_esistente
)

def _calcola_dati_sistemi_attivi():
    dati_sys = {}
    gruppi_sistemi, gruppo_corrente = [], set()
    for r in st.session_state.registro_spese:
        desc_r = str(r.get("Descrizione", ""))
        if desc_r.startswith("[Sistema"):
            if "Col.1]" in desc_r and gruppo_corrente:
                gruppi_sistemi.append(gruppo_corrente)
                gruppo_corrente = set()
            if r.get("Stato") != "❌ PERSA":
                for ev in str(r.get("Dettagli", "")).strip().split("~"):
                    parti = ev.split("^")
                    if len(parti) >= 4:
                        gruppo_corrente.add((parti[1].strip(), parti[2].strip(), parti[3].strip()))
        elif gruppo_corrente:
            gruppi_sistemi.append(gruppo_corrente)
            gruppo_corrente = set()
    if gruppo_corrente:
        gruppi_sistemi.append(gruppo_corrente)

    for grp in gruppi_sistemi:
        for c_s, t_s, e_s in grp:
            kc, kt = chiave_giocata(c_s, e_s), chiave_giocata(t_s, e_s)
            dati_sys[kc] = dati_sys.get(kc, 0) + 1
            dati_sys[kt] = dati_sys.get(kt, 0) + 1
    return dati_sys

@st.fragment
def _pannello_sviluppo_veloce(lista_v):
    cnt_v = sum(1 for x in lista_v if x["Profilo"] == "🟢 Prudente")
    cnt_g = sum(1 for x in lista_v if x["Profilo"] == "🟡 Equilibrato")
    cnt_r = sum(1 for x in lista_v if x["Profilo"] == "🔴 Quota Alta")
    st.success(f"Trovate {len(lista_v)} giocate inedite: 🟢 {cnt_v} Prudente | 🟡 {cnt_g} Equilibrato | 🔴 {cnt_r} Quota Alta")

    filtro_prof = st.radio(
        "Filtra lista:",
        (f"🌈 Tutti ({len(lista_v)})", f"🟢 Prudente ({cnt_v})", f"🟡 Equilibrato ({cnt_g})", f"🔴 Quota Alta ({cnt_r})"),
        horizontal=True,
        key="rad_filtro_all3"
    )

    st.markdown("### 1. Tabella Veloce Partite (Tocca una cella per modificare Quota o Esito)")
    righe_vis = [x for x in lista_v if filtro_prof.startswith("🌈") or x["Profilo"] == filtro_prof.split(" (")[0]]
    df_edit = pd.DataFrame([{
        "Usa": True,
        "Livello": x["Profilo"],
        "Data": x["Data"],
        "Partita": x["Partita"],
        "Esito": x["Esito"],
        "Quota": float(x["Quota"]),
        "Prob %": x["Tua Prob."],
        "EV": x["Vantaggio"]
    } for x in righe_vis])

    df_mod = st.data_editor(
        df_edit,
        hide_index=True,
        use_container_width=True,
        column_config={
            "Usa": st.column_config.CheckboxColumn("Usa", default=True),
            "Livello": st.column_config.TextColumn("Livello", disabled=True),
            "Data": st.column_config.TextColumn("Data", disabled=True),
            "Partita": st.column_config.TextColumn("Partita", disabled=True),
            "Esito": st.column_config.SelectboxColumn("Esito", options=["Segno 1", "Segno X", "Segno 2", "Over 2.5", "Under 2.5", "Gol (GG)", "NoGol (NG)"]),
            "Quota": st.column_config.NumberColumn("Quota Sisal", min_value=1.01, max_value=50.0, step=0.05, format="%.2f"),
            "Prob %": st.column_config.TextColumn("Prob.", disabled=True),
            "EV": st.column_config.TextColumn("EV", disabled=True),
        },
        key="editor_quote_veloce"
    )

    righe_attive = []
    for idx_row, row in df_mod.iterrows():
        if row["Usa"]:
            orig = righe_vis[idx_row]
            righe_attive.append({
                "Profilo": orig["Profilo"], "casa": orig["casa"], "trasf": orig["trasf"],
                "code": orig["code"], "Esito": row["Esito"], "Quota": float(row["Quota"]),
                "Data": orig["Data"], "Prob": orig["p_num"]
            })

    if not righe_attive:
        return

    st.markdown("---")
    st.markdown("### 2. Sviluppo Separato per Livello (Aggiornamento Istantaneo)")
    sviluppo_modo = st.radio("Formato:", ("🎯 Sistema a Correzione d'Errore", "🤖 Combinazioni Multiple"), horizontal=True, key="rad_sviluppo_a3")
    for idx_liv, liv_nome in enumerate(PROFILI.keys()):
        righe_liv = [x for x in righe_attive if x["Profilo"] == liv_nome]
        if not righe_liv:
            continue

        with st.expander(f"{liv_nome} — {len(righe_liv)} partite selezionate", expanded=True):
            sc_use = righe_liv[:MAX_PARTITE_SISTEMA]
            n_cur = len(sc_use)

            if sviluppo_modo.startswith("🤖"):
                if n_cur < 2:
                    st.info("Servono almeno 2 partite per generare combinazioni.")
                    continue
                max_m = min(6, n_cur)
                k_mult = st.slider(f"Partite per schedina ({liv_nome}):", 2, max_m, min(3, max_m), key=f"sl_m_{idx_liv}") if max_m > 2 else 2
                comb_list = list(combinations(sc_use, k_mult))
                imp_u = st.number_input(f"Puntata per schedina (€):", min_value=0.5, value=1.0, step=0.5, key=f"imp_m_{idx_liv}")
                titolo_salva = f"📌 Salva Tutte le {len(comb_list)} Schedine ({liv_nome})"
                prefisso_pag = f"Comb. {liv_nome} {k_mult}/{n_cur}"
            else:
                if n_cur < 3:
                    st.info("Servono almeno 3 partite per sviluppare un Sistema.")
                    continue
                c1, c2 = st.columns(2)
                opz_err = [1] if n_cur == 3 else list(range(1, n_cur))
                err_amm = c1.selectbox("Errori ammessi:", opz_err, format_func=lambda x: f"{x} err. ({n_cur - x}/{n_cur})", key=f"err_s_{idx_liv}")
                imp_u = c2.number_input("Puntata per colonna (€):", min_value=0.5, value=1.0, step=0.5, key=f"imp_s_{idx_liv}")
                k_mult = n_cur - err_amm
                comb_list = list(combinations(sc_use, k_mult))
                titolo_salva = f"📌 Salva Tutte le {len(comb_list)} Colonne ({liv_nome})"
                prefisso_pag = f"Sistema {liv_nome} {k_mult}/{n_cur}"

            n_col = len(comb_list)
            spesa_tot = round(n_col * imp_u, 2)
            vincite = [round(imp_u * eval("*".join(str(m["Quota"]) for m in c)), 2) for c in comb_list]
            v_min, v_max = min(vincite), round(sum(vincite), 2)

            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Schedine / Col.", f"{n_col}", f"{k_mult} su {n_cur}")
            m2.metric("Spesa Totale", f"{spesa_tot:.2f} €", f"{imp_u:.2f} € cad.")
            m3.metric("Vincita Min (1)", f"{v_min:.2f} €", f"{v_min - spesa_tot:+.2f} €")
            m4.metric("Vincita Max", f"{v_max:.2f} €", "Tutte prese")

            for i_c, comb in enumerate(comb_list, 1):
                q_c = 1.0
                txt = []
                for m in comb:
                    q_c *= m["Quota"]
                    txt.append(f"**{m['casa']}-{m['trasf']}** ({m['Esito']} @ {m['Quota']:.2f})")
                v_c = round(imp_u * q_c, 2)
                badge = "✅" if v_c >= spesa_tot else "⚠️"
                st.markdown(f"**#{i_c}** (Q.{q_c:.2f} ➡️ **{v_c:.2f} €** {badge}): " + " + ".join(txt))

            if st.button(titolo_salva, type="primary", key=f"save_all_{idx_liv}"):
                salvate = 0
                for i_c, comb in enumerate(comb_list, 1):
                    dup, _ = verifica_schedina_esistente([(m["casa"], m["trasf"], m["Esito"]) for m in comb])
                    if dup:
                        continue
                    q_c = 1.0
                    dett_c, nomi_c = [], []
                    for m in comb:
                        q_c *= m["Quota"]
                        kc, kt = chiave_giocata(m["casa"], m["Esito"]), chiave_giocata(m["trasf"], m["Esito"])
                        st.session_state.storico_squadre[kc] = st.session_state.storico_squadre.get(kc, 0) + 1
                        st.session_state.storico_squadre[kt] = st.session_state.storico_squadre.get(kt, 0) + 1
                        dett_c.append(f"{m['code']}^{m['casa']}^{m['trasf']}^{m['Esito']}^{m['Data']}")
                        nomi_c.append(f"{m['casa']}-{m['trasf']} ({m['Esito']})")
                    st.session_state.registro_spese.append({
                        "Data": date.today(), "Pagina": prefisso_pag,
                        "Descrizione": f"[Sistema {liv_nome} {k_mult}/{n_cur} Col.{i_c}] Q.{q_c:.2f}: {', '.join(nomi_c)}",
                        "Speso (€)": float(imp_u), "Vinto (€)": 0.0,
                        "Potenziale (€)": round(imp_u * q_c, 2), "Stato": "⏳ In corso", "Dettagli": "~".join(dett_c)
                    })
                    salvate += 1
                salva_tutto_su_url()
                st.success(f"Salvate {salvate} giocate nel registro!")
                st.rerun()

def mostra_tab_crea(max_giocate_sq):
    st.subheader("🎯 Estrazione Automatica Giocate Non Ancora Fatte")
    st.caption("Estrae tutte le partite inedite nei 3 livelli senza mischiarle, con tabella rapida di modifica quote.")

    max_g_sys = max_giocate_sq if isinstance(max_giocate_sq, int) else 3
    top_camps = [k for k, v in CAMPIONATI.items() if v["top"]]
    camp_sel = st.multiselect("Campionati (1 credito API per campionato):", list(CAMPIONATI.keys()), default=top_camps, key="sys_multi_camp")

    oggi_s = (datetime.now(timezone.utc) + timedelta(hours=1)).date()
    c1, c2 = st.columns(2)
    d_da = c1.date_input("Dal giorno", value=oggi_s, key="sys_da")
    d_a = c2.date_input("Al giorno", value=oggi_s + timedelta(days=7), key="sys_a")

    if st.button("⚡ Estrai Tutte le Giocate Non Ancora Fatte (Tutti e 3 i Profili)", type="primary", key="btn_estrai_all3"):
        if not camp_sel:
            st.warning("Seleziona almeno un campionato.")
        else:
            with st.spinner("Estrazione rapida su tutti e 3 i profili..."):
                dati_sys = _calcola_dati_sistemi_attivi()
                gia_giocate = estrai_singole_gia_giocate()
                lista_all3, partite_viste = [], set()

                for nc in camp_sel:
                    inf = CAMPIONATI[nc]
                    df = carica_dati(inf["code"])
                    if len(df) < 10: continue
                    sqs = df['HomeTeam'].unique()
                    dati_o, rem = scarica_quote(inf["odds"])
                    if str(rem).isdigit():
                        st.session_state.rem_api = rem

                    for ev in dati_o:
                        try:
                            dt_it = datetime.fromisoformat(ev.get('commence_time', '').replace("Z", "+00:00")) + timedelta(hours=1)
                            if dt_it < datetime.now(timezone.utc) + timedelta(hours=1) or not (d_da <= dt_it.date() <= d_a): continue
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
                                profilo_tag = next((nome for nome, lim in PROFILI.items() if lim["q_min"] <= q <= lim["q_max"] and p >= lim["prob_min"] and ev_val >= lim["ev_min"]), None)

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

    if st.session_state.get("lista_all3_giocate"):
        _pannello_sviluppo_veloce(st.session_state["lista_all3_giocate"])
