import streamlit as st
from motore import salva_tutto_su_url, chiave_giocata
from risultati_engine import verifica_esito_singolo

def render_singola_schedina(idx, r, codice_to_camp, pfx="sng"):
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
                badge_ev = f" — ✅ **({ris_s})**" if st_s == "VINTA" else (f" — ❌ **({ris_s})**" if st_s == "PERSA" else " — ⏳")
                ora_txt = f"🕒 `{dt_ev}` | " if dt_ev else ""
                st.markdown(f"• {ora_txt}**{parti[1]} vs {parti[2]}** ➡️ `{parti[3]}`{badge_ev}")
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
            opz_es = ("Segno 1", "Segno X", "Segno 2", "Over 2.5", "Under 2.5", "Gol (GG)", "NoGol (NG)")
            for i_ev, ev_d in enumerate(eventi_parsed):
                st.caption(f"Partita #{i_ev+1} ({codice_to_camp.get(ev_d['code'], ev_d['code'])})")
                ec1, ec2 = st.columns(2)
                n_casa = ec1.text_input("Casa", value=ev_d["casa"], key=f"c_{uid}_{i_ev}")
                n_trasf = ec2.text_input("Ospite", value=ev_d["trasf"], key=f"t_{uid}_{i_ev}")
                ec3, ec4 = st.columns(2)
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

            st.session_state.registro_spese[idx]["Speso (€)"] = float(nuovo_speso)
            st.session_state.registro_spese[idx]["Potenziale (€)"] = float(round(nuovo_speso * nuovo_molt, 2))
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
