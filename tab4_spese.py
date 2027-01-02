import streamlit as st
import pandas as pd
from datetime import datetime, timezone, timedelta, date
from motore import CAMPIONATI, salva_tutto_su_url, _leggi_github
from risultati_engine import chiave_match, riapri_schedine_con_partita, controlla_tutte_le_giocate
from schedina_card import render_singola_schedina

def _parse_dt_partita(ora_str, anno_rif):
    if not ora_str or "/" not in ora_str:
        return None
    try:
        return datetime.strptime(f"{ora_str.strip()}/{anno_rif}", "%d/%m %H:%M/%Y")
    except:
        return None

def _schedina_ha_partita_live(r, ora_now_naive):
    if r.get("Stato") != "⏳ In corso":
        return False
    for ev in str(r.get("Dettagli", "")).strip().split("~"):
        parti = ev.split("^")
        if len(parti) >= 5 and parti[4]:
            dt_obj = _parse_dt_partita(parti[4], ora_now_naive.year)
            if dt_obj and 0 <= (ora_now_naive - dt_obj).total_seconds() / 60.0 <= 125:
                return True
    return False

def mostra_tab4():
    if "risultati_manuali_match" not in st.session_state or not isinstance(st.session_state.risultati_manuali_match, dict):
        dati_gh, _ = _leggi_github()
        st.session_state["risultati_manuali_match"] = (dati_gh.get("risultati_manuali") if dati_gh and isinstance(dati_gh.get("risultati_manuali"), dict) else {})

    st.subheader("💶 Registro Spese, Live & Verifica Risultati")
    if st.button("🔄 Verifica Risultati Concluse (CSV + API)", type="primary"):
        with st.spinner("Controllo risultati ufficiali..."):
            n_agg = controlla_tutte_le_giocate()
            if n_agg > 0:
                st.success(f"Aggiornate {n_agg} giocate!")
                st.rerun()
            else:
                st.info("Nessuna nuova schedina conclusa automaticamente.")

    ora_now_naive = (datetime.now(timezone.utc) + timedelta(hours=1)).replace(tzinfo=None)
    partite_crono, tutte_le_partite_reg, partite_senza_ora = {}, {}, {}

    for r in st.session_state.registro_spese:
        for ev in str(r.get("Dettagli", "")).strip().split("~"):
            parti = ev.split("^")
            if len(parti) >= 4:
                km = chiave_match(parti[1], parti[2])
                ris_es = st.session_state["risultati_manuali_match"].get(km)
                et_m = f"{parti[1]} vs {parti[2]} [SALVATO: {ris_es[0]}-{ris_es[1]}]" if ris_es else f"{parti[1]} vs {parti[2]}"
                tutte_le_partite_reg[et_m] = (parti[1], parti[2])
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
            for pm in sorted(partite_crono.values(), key=lambda x: x["dt"] if x["dt"] else datetime(2099, 12, 31)):
                stato_live = "⏳ In programma"
                if pm["dt"]:
                    diff_m = (ora_now_naive - pm["dt"]).total_seconds() / 60.0
                    if 0 <= diff_m <= 125:
                        stato_live = "🔴 **IN CORSO ORA**"
                    elif diff_m > 125:
                        stato_live = "🏁 **Terminata (attesa risultato)**"
                ora_b = f"`{pm['ora']}`" if pm["ora"] else "`Orario N/D`"
                st.markdown(f"• {stato_live} | 🕒 {ora_b} — **{pm['casa']} vs {pm['trasf']}** *(Giocato: `{', '.join(sorted(pm['esiti']))}`)*")
        else:
            st.caption("Nessuna partita in attesa in calendario.")

    if partite_senza_ora:
        with st.expander(f"⚠️ Imposta Data e Ora alle Partite Senza Orario ({len(partite_senza_ora)})", expanded=True):
            scelta_no = st.selectbox("Scegli partita senza data/ora:", sorted(partite_senza_ora.keys()), key="sel_no_ora_match")
            c_no, t_no = partite_senza_ora[scelta_no]
            km_no = chiave_match(c_no, t_no)
            cd1, cd2 = st.columns(2)
            d_in = cd1.date_input("Data partita:", value=ora_now_naive.date(), key=f"d_no_{km_no}")
            t_in = cd2.time_input("Ora inizio:", value=datetime.strptime("15:00", "%H:%M").time(), step=900, key=f"t_no_{km_no}")
            if st.button("💾 Salva Data e Ora su Tutte le Schedine", type="primary", key="btn_save_no_ora"):
                nuova_ora = f"{d_in.strftime('%d/%m')} {t_in.strftime('%H:%M')}"
                for r in st.session_state.registro_spese:
                    dett = str(r.get("Dettagli", "")).strip()
                    if not dett:
                        continue
                    nuovi_ev, mod = [], False
                    for ev in dett.split("~"):
                        parti = ev.split("^")
                        if len(parti) >= 4 and chiave_match(parti[1], parti[2]) == km_no:
                            nuovi_ev.append(f"{parti[0]}^{parti[1]}^{parti[2]}^{parti[3]}^{nuova_ora}")
                            mod = True
                        else:
                            nuovi_ev.append(ev)
                    if mod:
                        r["Dettagli"] = "~".join(nuovi_ev)
                salva_tutto_su_url()
                st.success(f"Orario `{nuova_ora}` salvato!")
                st.rerun()

    with st.expander("⚽ Inserisci, Modifica o Cancella Risultato Partita", expanded=False):
        if tutte_le_partite_reg:
            scelta_m = st.selectbox("Seleziona la partita:", sorted(tutte_le_partite_reg.keys()), key="sel_match_all_res")
            c_sel, t_sel = tutte_le_partite_reg[scelta_m]
            km_sel = chiave_match(c_sel, t_sel)
            ris_att = st.session_state["risultati_manuali_match"].get(km_sel, [1, 0])
            gc1, gc2 = st.columns(2)
            gol_c = gc1.number_input("Gol Casa:", min_value=0, max_value=20, value=int(ris_att[0]), step=1, key=f"gc_new_{km_sel}")
            gol_t = gc2.number_input("Gol Ospite:", min_value=0, max_value=20, value=int(ris_att[1]), step=1, key=f"gt_new_{km_sel}")
            br1, br2 = st.columns(2)
            if br1.button("💾 Salva / Aggiorna Risultato", type="primary", key="btn_save_all_res"):
                st.session_state["risultati_manuali_match"][km_sel] = [int(gol_c), int(gol_t)]
                riapri_schedine_con_partita(km_sel)
                controlla_tutte_le_giocate()
                st.rerun()
            if br2.button("🗑️ Cancella Risultato / Riapri", key="btn_del_salv_res"):
                st.session_state["risultati_manuali_match"].pop(km_sel, None)
                riapri_schedine_con_partita(km_sel)
                salva_tutto_su_url()
                st.rerun()

    st.markdown("---")
    tipo_filtro = st.radio("Periodo bilancio:", ("Dall'inizio (Totale)", "Da data a data specifica"), horizontal=True)
    lista_spese = st.session_state.registro_spese
    if not lista_spese:
        st.info("Nessuna giocata salvata finora.")
        return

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
        with st.expander("📊 Report Qualità Pronostici (Rendimento per Strategia)", expanded=False):
            df_rep = df_filtrato.copy()
            df_rep["Strategia"] = df_rep["Descrizione"].apply(lambda d: "🎯 Sistemi" if str(d).startswith("[Sistema") else ("🤖 Multiple Auto" if str(d).startswith("[Multipla") else ("🔎 Singole" if str(d).startswith("[Singola") else "✍️ Manuali")))
            righe_rep = []
            for strat, grp in df_rep.groupby("Strategia"):
                chiuse_g = grp[grp["Stato"].isin(["✅ VINTA", "❌ PERSA"])]
                vinte_g = len(grp[grp["Stato"] == "✅ VINTA"])
                win_rate = f"{(vinte_g / len(chiuse_g) * 100):.0f}%" if len(chiuse_g) > 0 else "N/D"
                net_g = grp["Vinto (€)"].sum() - grp["Speso (€)"].sum()
                righe_rep.append({"Strategia": strat, "Giocate": len(grp), "Vinte / Chiuse": f"{vinte_g}/{len(chiuse_g)}", "% Successo": win_rate, "Speso (€)": f"{grp['Speso (€)'].sum():.2f}", "Netto (€)": f"{net_g:+.2f} €"})
            st.dataframe(pd.DataFrame(righe_rep), hide_index=True, use_container_width=True)

    blocchi_vis, gruppo_sys = [], []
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

    blocchi_class, cnt_live, cnt_attesa, cnt_chiuse = [], 0, 0, 0
