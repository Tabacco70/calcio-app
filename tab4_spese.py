import streamlit as st
import pandas as pd
import requests
from datetime import datetime, timezone, timedelta, date
from motore import URL_API, CAMPIONATI, norm, carica_dati, salva_tutto_su_url, chiave_giocata, get_chiave_api_attiva, _leggi_github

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
def _parse_dt_partita(ora_str, anno_rif):
    if not ora_str or "/" not in ora_str: return None
    try:
        dt = datetime.strptime(f"{ora_str.strip()}/{anno_rif}", "%d/%m %H:%M/%Y")
        return dt
    except:
        return None

def _schedina_ha_partita_live(r, ora_now_naive):
    if r.get("Stato") != "⏳ In corso":
        return False
    dett = str(r.get("Dettagli", "")).strip()
    for ev in dett.split("~"):
        parti = ev.split("^")
        if len(parti) >= 5 and parti[4]:
            dt_obj = _parse_dt_partita(parti[4], ora_now_naive.year)
            if dt_obj:
                diff_min = (ora_now_naive - dt_obj).total_seconds() / 60.0
                if 0 <= diff_min <= 125:
                    return True
    return False

def _render_singola_schedina(idx, r, codice_to_camp, pfx="sng"):
    uid = f"{pfx}_{idx}"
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
    if b_v.button("✅ Vinta", key=f"win_{uid}"):
        st.session_state.registro_spese[idx]["Stato"] = "✅ VINTA"
        st.session_state.registro_spese[idx]["Vinto (€)"] = float(pot_r)
        salva_tutto_su_url()
        st.rerun()
    if b_p.button("❌ Persa", key=f"loss_{uid}"):
        st.session_state.registro_spese[idx]["Stato"] = "❌ PERSA"
        st.session_state.registro_spese[idx]["Vinto (€)"] = 0.0
        salva_tutto_su_url()
        st.rerun()
    if b_c.button("⏳ In Corso", key=f"open_{uid}"):
        st.session_state.registro_spese[idx]["Stato"] = "⏳ In corso"
        st.session_state.registro_spese[idx]["Vinto (€)"] = 0.0
        salva_tutto_su_url()
        st.rerun()

    with st.expander("✏️ Modifica Importo, Squadre, Data/Ora o Elimina"):
        m_c1, m_c2, m_c3 = st.columns(3)
        nuovo_speso = m_c1.number_input("Importo Speso (€)", min_value=0.0, value=speso_r, step=0.5, key=f"sp_{uid}")
        nuovo_molt = m_c2.number_input("Moltiplicatore", min_value=1.00, value=max(1.00, molt_attuale), step=0.05, format="%.2f", key=f"ml_{uid}")
        nuovo_vinto = m_c3.number_input("Vinto Incassato (€)", min_value=0.0, value=vinto_r, step=1.0, key=f"vn_{uid}")

        nuovi_eventi = []
        if eventi_parsed:
            st.markdown("**Modifica Squadre, Esito o Data/Ora (es. `04/01 18:00`):**")
            for i_ev, ev_d in enumerate(eventi_parsed):
                st.caption(f"Partita #{i_ev+1} ({codice_to_camp.get(ev_d['code'], ev_d['code'])})")
                ec1, ec2 = st.columns(2)
                n_casa = ec1.text_input("Casa", value=ev_d["casa"], key=f"c_{uid}_{i_ev}")
                n_trasf = ec2.text_input("Ospite", value=ev_d["trasf"], key=f"t_{uid}_{i_ev}")
                ec3, ec4 = st.columns(2)
                opz_es = ("Segno 1", "Segno X", "Segno 2", "Over 2.5", "Under 2.5", "Gol (GG)", "NoGol (NG)")
                idx_es = opz_es.index(ev_d["esito"]) if ev_d["esito"] in opz_es else 0
                n_esito = ec3.selectbox("Esito", opz_es, index=idx_es, key=f"e_{uid}_{i_ev}")
                n_ora = ec4.text_input("Data/Ora (GG/MM HH:MM)", value=ev_d["ora"], placeholder="Es. 04/01 18:00", key=f"o_{uid}_{i_ev}")
                nuovi_eventi.append({"code": ev_d["code"], "casa": n_casa.strip(), "trasf": n_trasf.strip(), "esito": n_esito, "ora": n_ora.strip()})

        c_act1, c_act2 = st.columns(2)
        if c_act1.button("💾 Salva Modifiche", type="primary", key=f"save_all_{uid}"):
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

        if c_act2.button("🗑️ Elimina Definitivamente", key=f"d_{uid}"):
            st.session_state.registro_spese.pop(idx)
            salva_tutto_su_url()
            st.rerun()
def mostra_tab4():
    if "risultati_manuali_match" not in st.session_state or not isinstance(st.session_state.risultati_manuali_match, dict):
        dati_gh, _ = _leggi_github()
        st.session_state["risultati_manuali_match"] = (dati_gh.get("risultati_manuali") if dati_gh and isinstance(dati_gh.get("risultati_manuali"), dict) else {})

    st.subheader("💶 Registro Spese, Live & Verifica Risultati")
    if st.button("🔄 Verifica Risultati Concluse (CSV + API)", type="primary"):
        with st.spinner("Controllo risultati ufficiali su campionati, coppe e API..."):
            n_agg = controlla_tutte_le_giocate()
            if n_agg > 0:
                st.success(f"Aggiornate {n_agg} giocate!")
                st.rerun()
            else:
                st.info("Nessuna nuova schedina conclusa automaticamente.")

    ora_now = datetime.now(timezone.utc) + timedelta(hours=1)
    ora_now_naive = ora_now.replace(tzinfo=None)
    partite_crono = {}
    tutte_le_partite_reg = {}
    partite_senza_ora = {}

    for r in st.session_state.registro_spese:
        dett = str(r.get("Dettagli", "")).strip()
        for ev in dett.split("~"):
            parti = ev.split("^")
            if len(parti) >= 4:
                km = _chiave_match(parti[1], parti[2])
                ris_esistente = st.session_state["risultati_manuali_match"].get(km)
                etichetta_m = f"{parti[1]} vs {parti[2]} [SALVATO: {ris_esistente[0]}-{ris_esistente[1]}]" if ris_esistente else f"{parti[1]} vs {parti[2]}"
                tutte_le_partite_reg[etichetta_m] = (parti[1], parti[2])
                dt_ev = parti[4].strip() if len(parti) >= 5 else ""
                if km not in st.session_state["risultati_manuali_match"] and r.get("Stato") == "⏳ In corso":
                    dt_obj = _parse_dt_partita(dt_ev, ora_now_naive.year)
                    if km not in partite_crono:
                        partite_crono[km] = {"casa": parti[1], "trasf": parti[2], "ora": dt_ev, "dt": dt_obj, "esiti": set()}
                    partite_crono[km]["esiti"].add(parti[3])
                    if not dt_ev:
                        partite_senza_ora[f"{parti[1]} vs {parti[2]}"] = (parti[1], parti[2])

    with st.expander(f"🕒 Partite Live & Prossime in Ordine Cronologico ({len(partite_crono)})", expanded=True):
        if partite_crono:
            lista_c = sorted(partite_crono.values(), key=lambda x: x["dt"] if x["dt"] else datetime(2099, 12, 31))
            for pm in lista_c:
                stato_live = "⏳ In programma"
                if pm["dt"]:
                    diff_min = (ora_now_naive - pm["dt"]).total_seconds() / 60.0
                    if 0 <= diff_min <= 125:
                        stato_live = "🔴 **IN CORSO ORA**"
                    elif diff_min > 125:
                        stato_live = "🏁 **Terminata (attesa risultato)**"
                ora_badge = f"`{pm['ora']}`" if pm["ora"] else "`Orario N/D`"
                esiti_str = ", ".join(sorted(pm["esiti"]))
                st.markdown(f"• {stato_live} | 🕒 {ora_badge} — **{pm['casa']} vs {pm['trasf']}** *(Giocato: `{esiti_str}`)*")
        else:
            st.caption("Nessuna partita in attesa in calendario.")

    if partite_senza_ora:
        with st.expander(f"⚠️ Imposta Data e Ora alle Partite Senza Orario ({len(partite_senza_ora)})", expanded=True):
            scelta_no_ora = st.selectbox("Scegli partita senza data/ora:", sorted(partite_senza_ora.keys()), key="sel_no_ora_match")
            c_no, t_no = partite_senza_ora[scelta_no_ora]
            km_no = _chiave_match(c_no, t_no)

            col_d_no, col_t_no = st.columns(2)
            d_no_in = col_d_no.date_input("Data partita:", value=ora_now_naive.date(), key=f"d_no_{km_no}")
            t_no_in = col_t_no.time_input("Ora inizio:", value=datetime.strptime("15:00", "%H:%M").time(), step=900, key=f"t_no_{km_no}")

            if st.button("💾 Salva Data e Ora su Tutte le Schedine", type="primary", key="btn_save_no_ora"):
                nuova_ora_str = f"{d_no_in.strftime('%d/%m')} {t_no_in.strftime('%H:%M')}"
                for r in st.session_state.registro_spese:
                    dett = str(r.get("Dettagli", "")).strip()
                    if not dett: continue
                    nuovi_ev_str = []
                    modificato = False
                    for ev in dett.split("~"):
                        parti = ev.split("^")
                        if len(parti) >= 4 and _chiave_match(parti[1], parti[2]) == km_no:
                            nuovi_ev_str.append(f"{parti[0]}^{parti[1]}^{parti[2]}^{parti[3]}^{nuova_ora_str}")
                            modificato = True
                        else:
                            nuovi_ev_str.append(ev)
                    if modificato:
                        r["Dettagli"] = "~".join(nuovi_ev_str)
                salva_tutto_su_url()
                st.success(f"Orario `{nuova_ora_str}` salvato su tutte le schedine con {c_no} vs {t_no}!")
                st.rerun()

    with st.expander("⚽ Inserisci, Modifica o Cancella Risultato Partita", expanded=False):
        if tutte_le_partite_reg:
            opz_all = sorted(tutte_le_partite_reg.keys())
            scelta_m = st.selectbox("Seleziona la partita:", opz_all, key="sel_match_all_res")
            c_sel, t_sel = tutte_le_partite_reg[scelta_m]
            km_sel = _chiave_match(c_sel, t_sel)
            ris_att = st.session_state["risultati_manuali_match"].get(km_sel, [1, 0])

            g_c1, g_c2 = st.columns(2)
            gol_c = g_c1.number_input("Gol Casa:", min_value=0, max_value=20, value=int(ris_att[0]), step=1, key=f"gc_new_{km_sel}")
            gol_t = g_c2.number_input("Gol Ospite:", min_value=0, max_value=20, value=int(ris_att[1]), step=1, key=f"gt_new_{km_sel}")

            b_res1, b_res2 = st.columns(2)
            if b_res1.button("💾 Salva / Aggiorna Risultato", type="primary", key="btn_save_all_res"):
                st.session_state["risultati_manuali_match"][km_sel] = [int(gol_c), int(gol_t)]
                _riapri_schedine_con_partita(km_sel)
                controlla_tutte_le_giocate()
                st.success(f"Salvato {c_sel} {int(gol_c)}-{int(gol_t)} {t_sel}!")
                st.rerun()

            if b_res2.button("🗑️ Cancella Risultato / Riapri", key="btn_del_salv_res"):
                if km_sel in st.session_state["risultati_manuali_match"]:
                    del st.session_state["risultati_manuali_match"][km_sel]
                _riapri_schedine_con_partita(km_sel)
                salva_tutto_su_url()
                st.success(f"Risultato di {c_sel} vs {t_sel} cancellato e schedine riaperte!")
                st.rerun()
    st.markdown("---")
    tipo_filtro = st.radio("Periodo bilancio:", ("Dall'inizio (Totale)", "Da data a data specifica"), horizontal=True)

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

            with st.expander("📊 Report Qualità Pronostici (Rendimento per Strategia)", expanded=False):
                df_rep = df_filtrato.copy()
                def _cat_strategia(desc):
                    d = str(desc)
                    if d.startswith("[Sistema"): return "🎯 Sistemi"
                    if d.startswith("[Multipla"): return "🤖 Multiple Auto"
                    if d.startswith("[Singola"): return "🔎 Singole"
                    return "✍️ Manuali"
                df_rep["Strategia"] = df_rep["Descrizione"].apply(_cat_strategia)
                righe_rep = []
                for strat, grp in df_rep.groupby("Strategia"):
                    tot_g = len(grp)
                    chiuse_g = grp[grp["Stato"].isin(["✅ VINTA", "❌ PERSA"])]
                    vinte_g = len(grp[grp["Stato"] == "✅ VINTA"])
                    win_rate = f"{(vinte_g / len(chiuse_g) * 100):.0f}%" if len(chiuse_g) > 0 else "N/D"
                    sp_g = grp["Speso (€)"].sum()
                    vn_g = grp["Vinto (€)"].sum()
                    net_g = vn_g - sp_g
                    righe_rep.append({
                        "Strategia": strat,
                        "Giocate": tot_g,
                        "Vinte / Chiuse": f"{vinte_g}/{len(chiuse_g)}",
                        "% Successo": win_rate,
                        "Speso (€)": f"{sp_g:.2f}",
                        "Netto (€)": f"{net_g:+.2f} €"
                    })
                st.dataframe(pd.DataFrame(righe_rep), hide_index=True, use_container_width=True)

        blocchi_vis = []
        gruppo_sys = []
        for idx, r in df_filtrato.iterrows():
            desc_r = str(r.get("Descrizione", ""))
            if desc_r.startswith("[Sistema"):
                if "Col.1]" in desc_r and gruppo_sys:
                    blocchi_vis.append(("SISTEMA", gruppo_sys))
                    gruppo_sys = []
                gruppo_sys.append((idx, r))
            else:
                if gruppo_sys:
                    blocchi_vis.append(("SISTEMA", gruppo_sys))
                    gruppo_sys = []
                blocchi_vis.append(("SINGOLA", [(idx, r)]))
        if gruppo_sys:
            blocchi_vis.append(("SISTEMA", gruppo_sys))

        blocchi_classificati = []
        cnt_live, cnt_attesa, cnt_chiuse = 0, 0, 0
        for tipo_b, items in reversed(blocchi_vis):
            ha_live = any(_schedina_ha_partita_live(x[1], ora_now_naive) for x in items)
            ha_corso = any(x[1].get("Stato") == "⏳ In corso" for x in items)
            if ha_live:
                cat = "LIVE"
                cnt_live += 1
            elif ha_corso:
                cat = "ATTESA"
                cnt_attesa += 1
            else:
                cat = "CHIUSE"
                cnt_chiuse += 1
            blocchi_classificati.append((cat, tipo_b, items))

        st.markdown("### 📋 Le tue Schedine e Sistemi Raggruppati")
        stato_filtro_vis = st.radio(
            "Filtra per stato:",
            (
                f"📋 Tutte ({len(blocchi_classificati)})",
                f"🔴 Live ora ({cnt_live})",
                f"⏳ Con partite in attesa ({cnt_attesa})",
                f"🏁 Chiuse ({cnt_chiuse})"
            ),
            horizontal=True,
            key="filtro_stato_schedine"
        )

        codice_to_camp = {v["code"]: k for k, v in CAMPIONATI.items()}

        for pos_b, (cat, tipo_b, items) in enumerate(blocchi_classificati):
            if stato_filtro_vis.startswith("🔴") and cat != "LIVE": continue
            if stato_filtro_vis.startswith("⏳") and cat != "ATTESA": continue
            if stato_filtro_vis.startswith("🏁") and cat != "CHIUSE": continue

            if tipo_b == "SINGOLA":
                idx, r = items[0]
                with st.container(border=True):
                    _render_singola_schedina(idx, r, codice_to_camp, pfx=f"sng_{pos_b}")
            else:
                speso_sys = sum(float(x[1].get("Speso (€)", 0.0)) for x in items)
                vinto_sys = sum(float(x[1].get("Vinto (€)", 0.0)) for x in items)
                pot_sys = sum(float(x[1].get("Potenziale (€)", 0.0)) for x in items)
                n_vinte = sum(1 for x in items if x[1].get("Stato") == "✅ VINTA")
                n_perse = sum(1 for x in items if x[1].get("Stato") == "❌ PERSA")
                n_corso = sum(1 for x in items if x[1].get("Stato") == "⏳ In corso")
                data_sys = items[0][1]["Data"]
                titolo_sys = items[0][1]["Pagina"]

                badge_live_sys = " 🔴 **LIVE ORA**" if cat == "LIVE" else ""
                if n_corso > 0:
                    stato_grp = f"⏳ In corso ({n_vinte} vinte, {n_perse} perse, {n_corso} in attesa){badge_live_sys}"
                elif n_vinte > 0:
                    stato_grp = f"✅ SISTEMA CHIUSO IN ATTIVO ({n_vinte}/{len(items)} colonne vinte)"
                else:
                    stato_grp = f"❌ SISTEMA PERSO (0/{len(items)} colonne)"

                with st.container(border=True):
                    st.markdown(f"### 🎯 {titolo_sys} ({len(items)} Colonne) — 📅 `{data_sys}`")
                    st.markdown(f"**Stato:** {stato_grp}")
                    st.markdown(f"💶 Speso Totale: **{speso_sys:.2f} €** | 💰 Incassato: **{vinto_sys:.2f} €** | 🎯 Vincita Max: **{pot_sys:.2f} €**")

                    with st.expander(f"📂 Vedi / Gestisci le {len(items)} Colonne del Sistema", expanded=False):
                        for pos_c, (idx_c, r_c) in enumerate(items):
                            st.markdown("---")
                            _render_singola_schedina(idx_c, r_c, codice_to_camp, pfx=f"sys_{pos_b}_{pos_c}")
    else:
        st.info("Nessuna giocata salvata finora.")
