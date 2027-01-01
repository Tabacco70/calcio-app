import streamlit as st
import pandas as pd
import requests
from datetime import datetime, timezone, timedelta, date
from motore import URL_API, CAMPIONATI, norm, carica_dati, salva_tutto_su_url, chiave_giocata, get_chiave_api_attiva

COPPE_EXTRA = ("soccer_fa_cup", "soccer_england_efl_cup", "soccer_spain_copa_del_rey", "soccer_italy_coppa_italia", "soccer_uefa_champs_league", "soccer_uefa_europa_league")

def _chiave_match(casa, trasf):
    return f"{casa.strip().lower()}|{trasf.strip().lower()}"

@st.cache_data(ttl=1800)
def _scarica_risultati_api(sport_key, api_key):
    try:
        res = requests.get(f"{URL_API}{sport_key}/scores/", params={"apiKey": api_key, "daysFrom": 3}, timeout=8)
        if res.status_code == 200:
            return res.json()
    except:
        pass
    return []

def _valuta_gol(hg, ag, esito):
    es = esito.replace("Segno ", "").strip()
    if es == "1": ok = (hg > ag)
    elif es == "X": ok = (hg == ag)
    elif es == "2": ok = (hg < ag)
    elif es == "Over 2.5": ok = ((hg + ag) > 2)
    elif es == "Under 2.5": ok = ((hg + ag) <= 2)
    elif es == "Gol (GG)": ok = (hg > 0 and ag > 0)
    elif es == "NoGol (NG)": ok = (hg == 0 or ag == 0)
    else: return "IN_CORSO", ""
    return ("VINTA" if ok else "PERSA"), f"{hg}-{ag}"

def verifica_esito_singolo(code_camp, casa, trasf, esito, data_giocata):
    ris_man = st.session_state.get("risultati_manuali_match") or {}
    km = _chiave_match(casa, trasf)
    if km in ris_man:
        hg, ag = ris_man[km]
        return _valuta_gol(int(hg), int(ag), esito)

    codici_da_provare = [code_camp] + [v["code"] for v in CAMPIONATI.values() if v["code"] != code_camp]
    for cd in codici_da_provare:
        df = carica_dati(cd)
        if df.empty: continue
        m = df[(df['HomeTeam'].str.strip().str.lower() == casa.strip().lower()) & (df['AwayTeam'].str.strip().str.lower() == trasf.strip().lower())]
        if len(m) > 0:
            riga = m.iloc[-1]
            if 'Date' in df.columns:
                try:
                    dt_partita = pd.to_datetime(str(riga['Date']).strip(), dayfirst=True, errors='coerce')
                    if pd.notna(dt_partita) and dt_partita.date() < (data_giocata - timedelta(days=1)):
                        continue
                except:
                    pass
            return _valuta_gol(int(riga['FTHG']), int(riga['FTAG']), esito)

    keys_api = [v["odds"] for v in CAMPIONATI.values() if v["code"] == code_camp] + list(COPPE_EXTRA) + [v["odds"] for v in CAMPIONATI.values()]
    nc, nt = norm(casa), norm(trasf)
    chiave_att = get_chiave_api_attiva()
    for sk in dict.fromkeys(keys_api):
        for ev in _scarica_risultati_api(sk, chiave_att):
            if not ev.get("completed"): continue
            ha, aa = ev.get("home_team", "").lower(), ev.get("away_team", "").lower()
            if (nc in ha or ha in nc) and (nt in aa or aa in nt):
                scores = ev.get("scores") or []
                hg, ag = None, None
                for sc in scores:
                    if sc.get("name", "").lower() == ha: hg = int(sc.get("score", 0))
                    elif sc.get("name", "").lower() == aa: ag = int(sc.get("score", 0))
                if hg is not None and ag is not None:
                    return _valuta_gol(hg, ag, esito)
    return "IN_CORSO", ""
def _riapri_schedine_con_partita(chiave_m):
    for r in st.session_state.registro_spese:
        dett = str(r.get("Dettagli", "")).strip()
        if not dett: continue
        contiene = False
        voci_coinvolte = []
        for ev in dett.split("~"):
            parti = ev.split("^")
            if len(parti) >= 4:
                voci_coinvolte.append((parti[1], parti[2], parti[3]))
                if _chiave_match(parti[1], parti[2]) == chiave_m:
                    contiene = True
        if contiene and r.get("Stato") in ("✅ VINTA", "❌ PERSA"):
            if r.get("Stato") == "❌ PERSA" and not str(r.get("Descrizione", "")).startswith("[Sistema"):
                for c_n, t_n, es_n in voci_coinvolte:
                    kc, kt = chiave_giocata(c_n, es_n), chiave_giocata(t_n, es_n)
                    st.session_state.storico_squadre[kc] = st.session_state.storico_squadre.get(kc, 0) + 1
                    st.session_state.storico_squadre[kt] = st.session_state.storico_squadre.get(kt, 0) + 1
            r["Stato"] = "⏳ In corso"
            r["Vinto (€)"] = 0.0

def controlla_tutte_le_giocate():
    st.cache_data.clear()
    aggiornate = 0
    for r in st.session_state.registro_spese:
        dett = str(r.get("Dettagli", "")).strip()
        if not dett or r.get("Stato") in ("✅ VINTA", "❌ PERSA"):
            continue
        stati_ev, voci_coinvolte = [], []
        for ev in dett.split("~"):
            parti = ev.split("^")
            if len(parti) >= 4:
                voci_coinvolte.append((parti[1], parti[2], parti[3]))
                st_sing, _ = verifica_esito_singolo(parti[0], parti[1], parti[2], parti[3], r["Data"])
                stati_ev.append(st_sing)
        if not stati_ev:
            continue
        if "PERSA" in stati_ev:
            r["Stato"], r["Vinto (€)"] = "❌ PERSA", 0.0
            if not str(r.get("Descrizione", "")).startswith("[Sistema"):
                for c_n, t_n, es_n in voci_coinvolte:
                    kc, kt = chiave_giocata(c_n, es_n), chiave_giocata(t_n, es_n)
                    if st.session_state.storico_squadre.get(kc, 0) > 0: st.session_state.storico_squadre[kc] -= 1
                    if st.session_state.storico_squadre.get(kt, 0) > 0: st.session_state.storico_squadre[kt] -= 1
            aggiornate += 1
        elif all(s == "VINTA" for s in stati_ev):
            r["Stato"] = "✅ VINTA"
            if float(r.get("Potenziale (€)", 0.0)) > 0:
                r["Vinto (€)"] = float(r.get("Potenziale (€)"))
            aggiornate += 1
    salva_tutto_su_url()
    return aggiornate

def mostra_tab4():
    if "risultati_manuali_match" not in st.session_state or not isinstance(st.session_state.risultati_manuali_match, dict):
        st.session_state["risultati_manuali_match"] = {}

    st.subheader("💶 Registro Spese & Verifica Risultati")
    if st.button("🔄 Verifica Risultati Concluse (CSV + API)", type="primary"):
        with st.spinner("Controllo risultati ufficiali su campionati, coppe e API..."):
            n_agg = controlla_tutte_le_giocate()
            if n_agg > 0:
                st.success(f"Aggiornate {n_agg} giocate!")
                st.rerun()
            else:
                st.info("Nessuna schedina intera ancora conclusa (usa il pannello qui sotto per inserire o modificare i risultati).")

    partite_attive = {}
    for r in st.session_state.registro_spese:
        if r.get("Stato") in ("✅ VINTA", "❌ PERSA"): continue
        dett = str(r.get("Dettagli", "")).strip()
        for ev in dett.split("~"):
            parti = ev.split("^")
            if len(parti) >= 4:
                km = _chiave_match(parti[1], parti[2])
                if km not in st.session_state["risultati_manuali_match"]:
                    partite_attive[f"{parti[1]} vs {parti[2]}"] = (parti[1], parti[2])

    with st.expander(f"⚽ Inserisci o Modifica Risultato Partita ({len(partite_attive)} in attesa)", expanded=True):
        if partite_attive:
            scelta_m = st.selectbox("Scegli la partita conclusa:", sorted(partite_attive.keys()), key="sel_match_man_res")
            g_c1, g_c2 = st.columns(2)
            gol_c = g_c1.number_input("Gol Casa:", min_value=0, max_value=20, value=1, step=1, key="gol_c_man")
            gol_t = g_c2.number_input("Gol Ospite:", min_value=0, max_value=20, value=0, step=1, key="gol_t_man")
            if st.button("💾 Applica Risultato a Tutte le Schedine", type="primary", key="btn_applica_ris"):
                c_sel, t_sel = partite_attive[scelta_m]
                st.session_state["risultati_manuali_match"][_chiave_match(c_sel, t_sel)] = [int(gol_c), int(gol_t)]
                controlla_tutte_le_giocate()
                st.success(f"Salvato {c_sel} {int(gol_c)}-{int(gol_t)} {t_sel}!")
                st.rerun()
        else:
            st.caption("Nessuna nuova partita in attesa.")

        ris_salv = st.session_state["risultati_manuali_match"]
        if ris_salv:
            st.markdown("---")
            st.markdown("**✏️ Modifica o Elimina Risultati Già Inseriti:**")
            mappa_edit = {f"{k.split('|')[0].title()} vs {k.split('|')[1].title()} ({v[0]}-{v[1]})": k for k, v in sorted(ris_salv.items())}
            sel_edit_lbl = st.selectbox("Seleziona risultato da correggere:", list(mappa_edit.keys()), key="sel_edit_ris_man")
            km_edit = mappa_edit[sel_edit_lbl]
            val_attuali = ris_salv[km_edit]

            ec1, ec2 = st.columns(2)
            nuovo_gc = ec1.number_input("Nuovi Gol Casa:", min_value=0, max_value=20, value=int(val_attuali[0]), step=1, key=f"ed_gc_{km_edit}")
            nuovo_gt = ec2.number_input("Nuovi Gol Ospite:", min_value=0, max_value=20, value=int(val_attuali[1]), step=1, key=f"ed_gt_{km_edit}")

            eb1, eb2 = st.columns(2)
            if eb1.button("🔄 Aggiorna Risultato", key="btn_upd_ris_man"):
                st.session_state["risultati_manuali_match"][km_edit] = [int(nuovo_gc), int(nuovo_gt)]
                _riapri_schedine_con_partita(km_edit)
                controlla_tutte_le_giocate()
                st.success("Risultato corretto e schedine ricalcolate!")
                st.rerun()
            if eb2.button("🗑️ Elimina Risultato", key="btn_del_ris_man"):
                del st.session_state["risultati_manuali_match"][km_edit]
                _riapri_schedine_con_partita(km_edit)
                controlla_tutte_le_giocate()
                st.success("Risultato eliminato e schedine riportate in corso!")
                st.rerun()
    st.markdown("---")
    f_col1, f_col2 = st.columns(2)
    tipo_filtro = f_col1.radio("Periodo bilancio:", ("Dall'inizio (Totale)", "Da data a data specifica"), horizontal=True)
    solo_in_corso = f_col2.checkbox("⏳ Mostra solo schedine In corso", value=False, key="chk_solo_corso")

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

        if solo_in_corso:
            df_da_mostrare = df_filtrato[df_filtrato["Stato"] == "⏳ In corso"]
        else:
            df_da_mostrare = df_filtrato

        if not df_filtrato.empty:
            with st.expander("📈 Grafici Andamento Bilancio", expanded=False):
                df_g = df_filtrato.copy()
                df_g["Netto Giorno (€)"] = df_g["Vinto (€)"] - df_g["Speso (€)"]
                df_giornaliero = df_g.groupby("Data", as_index=True)[["Speso (€)", "Vinto (€)", "Netto Giorno (€)"]].sum().sort_index()
                df_giornaliero["Bilancio Cumulativo (€)"] = df_giornaliero["Netto Giorno (€)"].cumsum()
                st.caption("Andamento Cumulativo Profitto / Perdita (€)")
                st.line_chart(df_giornaliero[["Bilancio Cumulativo (€)"]], height=220)
                st.caption("Confronto Speso vs Incassato per Giorno (€)")
                st.bar_chart(df_giornaliero[["Speso (€)", "Vinto (€)"]], height=220)

        st.markdown(f"### 📋 Le tue Schedine ({len(df_da_mostrare)})")
        codice_to_camp = {v["code"]: k for k, v in CAMPIONATI.items()}

        for idx, r in df_da_mostrare.iloc[::-1].iterrows():
            with st.container(border=True):
                stato_r = r.get("Stato", "⏳ In corso")
                speso_r = float(r.get("Speso (€)", 0.0))
                pot_r = float(r.get("Potenziale (€)", 0.0))
                vinto_r = float(r.get("Vinto (€)", 0.0))
                molt_attuale = round(pot_r / speso_r, 2) if speso_r > 0 and pot_r > 0 else 1.01
                origine = r['Descrizione'].split(':')[0]

                st.markdown(f"**{stato_r}** — 📅 Giocata il `{r['Data']}`")
                st.caption(f"Provenienza: {origine}")
                st.markdown(f"💶 Speso: **{speso_r:.2f} €** | ✖️ Molt.: **{molt_attuale:.2f}** | 🎯 Vincita Pot.: **{pot_r:.2f} €**")

                dett = str(r.get("Dettagli", "")).strip()
                eventi_parsed = []
                if dett:
                    for ev in dett.split("~"):
                        parti = ev.split("^")
                        if len(parti) >= 4:
                            dt_ev = parti[4] if len(parti) >= 5 else ""
                            eventi_parsed.append({"code": parti[0], "casa": parti[1], "trasf": parti[2], "esito": parti[3], "ora": dt_ev})
                            badge_ev = ""
                            if stato_r == "⏳ In corso":
                                st_s, ris_s = verifica_esito_singolo(parti[0], parti[1], parti[2], parti[3], r["Data"])
                                if st_s == "VINTA": badge_ev = f" — ✅ **({ris_s})**"
                                elif st_s == "PERSA": badge_ev = f" — ❌ **({ris_s})**"
                                else: badge_ev = " — ⏳"
                            if dt_ev:
                                st.markdown(f"• 🕒 `{dt_ev}` | **{parti[1]} vs {parti[2]}** ➡️ `{parti[3]}`{badge_ev}")
                            else:
                                st.markdown(f"• **{parti[1]} vs {parti[2]}** ➡️ `{parti[3]}`{badge_ev}")
                else:
                    st.write(r["Descrizione"])

                if vinto_r > 0:
                    st.success(f"💰 Incassato: **{vinto_r:.2f} €**")

                b_v, b_p, b_c = st.columns(3)
                if b_v.button("✅ Segna Vinta", key=f"win_{idx}"):
                    st.session_state.registro_spese[idx]["Stato"] = "✅ VINTA"
                    st.session_state.registro_spese[idx]["Vinto (€)"] = float(pot_r)
                    salva_tutto_su_url()
                    st.rerun()
                if b_p.button("❌ Segna Persa", key=f"loss_{idx}"):
                    st.session_state.registro_spese[idx]["Stato"] = "❌ PERSA"
                    st.session_state.registro_spese[idx]["Vinto (€)"] = 0.0
                    salva_tutto_su_url()
                    st.rerun()
                if b_c.button("⏳ In Corso", key=f"open_{idx}"):
                    st.session_state.registro_spese[idx]["Stato"] = "⏳ In corso"
                    st.session_state.registro_spese[idx]["Vinto (€)"] = 0.0
                    salva_tutto_su_url()
                    st.rerun()

                with st.expander("✏️ Modifica Importo, Squadre o Elimina"):
                    m_c1, m_c2, m_c3 = st.columns(3)
                    nuovo_speso = m_c1.number_input("Importo Speso (€)", min_value=0.0, value=speso_r, step=0.5, key=f"sp_{idx}")
                    nuovo_molt = m_c2.number_input("Moltiplicatore", min_value=1.00, value=max(1.00, molt_attuale), step=0.05, format="%.2f", key=f"ml_{idx}")
                    nuovo_vinto = m_c3.number_input("Vinto Incassato (€)", min_value=0.0, value=vinto_r, step=1.0, key=f"vn_{idx}")

                    nuovi_eventi = []
                    if eventi_parsed:
                        st.markdown("**Modifica Squadre / Esito (svuota il nome per rimuovere la partita):**")
                        for i_ev, ev_d in enumerate(eventi_parsed):
                            st.caption(f"Partita #{i_ev+1} ({codice_to_camp.get(ev_d['code'], ev_d['code'])})")
                            ec1, ec2, ec3 = st.columns(3)
                            n_casa = ec1.text_input("Casa", value=ev_d["casa"], key=f"c_{idx}_{i_ev}")
                            n_trasf = ec2.text_input("Ospite", value=ev_d["trasf"], key=f"t_{idx}_{i_ev}")
                            opz_es = ("Segno 1", "Segno X", "Segno 2", "Over 2.5", "Under 2.5", "Gol (GG)", "NoGol (NG)")
                            idx_es = opz_es.index(ev_d["esito"]) if ev_d["esito"] in opz_es else 0
                            n_esito = ec3.selectbox("Esito", opz_es, index=idx_es, key=f"e_{idx}_{i_ev}")
                            nuovi_eventi.append({"code": ev_d["code"], "casa": n_casa.strip(), "trasf": n_trasf.strip(), "esito": n_esito, "ora": ev_d["ora"]})

                    c_act1, c_act2 = st.columns(2)
                    if c_act1.button("💾 Salva Modifiche", type="primary", key=f"save_all_{idx}"):
                        if not str(r.get("Descrizione", "")).startswith("[Sistema"):
                            for old_ev in eventi_parsed:
                                kc_old, kt_old = chiave_giocata(old_ev["casa"], old_ev["esito"]), chiave_giocata(old_ev["trasf"], old_ev["esito"])
                                if st.session_state.storico_squadre.get(kc_old, 0) > 0: st.session_state.storico_squadre[kc_old] -= 1
                                if st.session_state.storico_squadre.get(kt_old, 0) > 0: st.session_state.storico_squadre[kt_old] -= 1

                        dett_agg, nomi_agg = [], []
                        for new_ev in nuovi_eventi:
                            if new_ev["casa"] and new_ev["trasf"]:
                                if not str(r.get("Descrizione", "")).startswith("[Sistema"):
                                    kc_new, kt_new = chiave_giocata(new_ev["casa"], new_ev["esito"]), chiave_giocata(new_ev["trasf"], new_ev["esito"])
                                    st.session_state.storico_squadre[kc_new] = st.session_state.storico_squadre.get(kc_new, 0) + 1
                                    st.session_state.storico_squadre[kt_new] = st.session_state.storico_squadre.get(kt_new, 0) + 1
                                dett_agg.append(f"{new_ev['code']}^{new_ev['casa']}^{new_ev['trasf']}^{new_ev['esito']}^{new_ev['ora']}")
                                nomi_agg.append(f"{new_ev['casa']}-{new_ev['trasf']} ({new_ev['esito']})")

                        nuovo_pot = round(nuovo_speso * nuovo_molt, 2)
                        st.session_state.registro_spese[idx]["Speso (€)"] = float(nuovo_speso)
                        st.session_state.registro_spese[idx]["Potenziale (€)"] = float(nuovo_pot)
                        st.session_state.registro_spese[idx]["Vinto (€)"] = float(nuovo_vinto)
                        if nuovo_vinto > 0:
                            st.session_state.registro_spese[idx]["Stato"] = "✅ VINTA"
                        if dett_agg:
                            st.session_state.registro_spese[idx]["Dettagli"] = "~".join(dett_agg)
                            st.session_state.registro_spese[idx]["Descrizione"] = f"{origine} Q.{nuovo_molt:.2f}: {', '.join(nomi_agg)}"

                        salva_tutto_su_url()
                        st.success("Schedina aggiornata!")
                        st.rerun()

                    if c_act2.button("🗑️ Elimina Definitivamente", key=f"d_{idx}"):
                        st.session_state.registro_spese.pop(idx)
                        salva_tutto_su_url()
                        st.rerun()
    else:
        st.info("Nessuna giocata salvata finora.")
