import streamlit as st
import pandas as pd
from datetime import date
from motore import CAMPIONATI, carica_dati, calcola_prob, calcola_kelly, mostra_riepilogo_giocate, salva_tutto_su_url, chiave_giocata, verifica_schedina_esistente

def mostra_tab1(budget, max_giocate_sq):
    mostra_riepilogo_giocate(max_giocate_sq)
    st.subheader("Confronto Statistico con Quote Sisal / Bookmaker")
    camp = st.selectbox("Seleziona Campionato", list(CAMPIONATI.keys()))
    code_c = CAMPIONATI[camp]["code"]
    df_c = carica_dati(code_c)
    if not df_c.empty:
        sq = sorted(df_c['HomeTeam'].unique())
        c1, c2 = st.columns(2)
        casa = c1.selectbox("Squadra Casa", sq, index=0)
        trasf = c2.selectbox("Squadra Ospite", sq, index=1 if len(sq) > 1 else 0)
        qc1, qc2, qc3, qc4, qc5 = st.columns(5)
        q_1 = qc1.number_input("Quota 1", min_value=0.0, step=0.05)
        q_x = qc2.number_input("Quota X", min_value=0.0, step=0.05)
        q_2 = qc3.number_input("Quota 2", min_value=0.0, step=0.05)
        q_ov = qc4.number_input("Over 2.5", min_value=0.0, step=0.05)
        q_un = qc5.number_input("Under 2.5", min_value=0.0, step=0.05)
        qg1, qg2, _ = st.columns(3)
        q_gg = qg1.number_input("Gol (GG)", min_value=0.0, step=0.05)
        q_ng = qg2.number_input("NoGol (NG)", min_value=0.0, step=0.05)
        if st.button("Calcola Probabilità e Verifica Quote", type="primary"):
            if casa == trasf:
                st.error("Seleziona due squadre diverse!")
            else:
                res = calcola_prob(df_c, casa, trasf)
                st.info(f"Gol Attesi: {casa} {res['gac']:.2f} - {res['gat']:.2f} {trasf} | Risultato Esatto: {res['ris']} ({res['pr']:.1f}%)")
                righe = list()
                for nm, pm, qb in (("Segno 1", res["1"], q_1), ("Segno X", res["X"], q_x), ("Segno 2", res["2"], q_2), ("Over 2.5", res["Over 2.5"], q_ov), ("Under 2.5", res["Under 2.5"], q_un), ("Gol (GG)", res["Gol (GG)"], q_gg), ("NoGol (NG)", res["NoGol (NG)"], q_ng)):
                    pq_book = round((1 / qb) * 100, 1) if qb > 1.0 else 0.0
                    diff = round(pm - pq_book, 1) if qb > 1.0 else 0.0
                    euro, perc = calcola_kelly(pm, qb, budget) if (qb > 1.0 and diff > 0) else (0.0, 0.0)
                    righe.append({"Mercato": nm, "Tua Prob. (%)": f"{pm:.1f}%", "Quota Equa": f"{100/pm:.2f}" if pm > 0 else "-", "Quota Sisal": f"{qb:.2f}" if qb > 1.0 else "-", "Prob. Sisal (%)": f"{pq_book:.1f}%" if qb > 1.0 else "-", "Vantaggio": f"{diff:+.1f}%" if qb > 1.0 else "-", "Puntata Consigliata": f"{euro:.2f} € ({perc}%)" if euro > 0 else "Non giocare"})
                st.table(pd.DataFrame(righe))
        st.markdown("---")
        r1, r2, r3 = st.columns(3)
        es_reg = r1.selectbox("Esito giocato su Sisal:", ("Segno 1", "Segno X", "Segno 2", "Over 2.5", "Under 2.5", "Gol (GG)", "NoGol (NG)"))
        q_reg = r2.number_input("Quota Sisal:", min_value=1.01, value=1.80, step=0.05)
        sp_reg = r3.number_input("Importo (€):", min_value=0.0, value=5.0, step=1.0)
        
        k_casa = chiave_giocata(casa, es_reg)
        k_trasf = chiave_giocata(trasf, es_reg)
        gc = st.session_state.storico_squadre.get(k_casa, 0)
        gt = st.session_state.storico_squadre.get(k_trasf, 0)
        if gc >= max_giocate_sq or gt >= max_giocate_sq:
            st.warning(f"⚠️ Limite raggiunto su **{es_reg}**: {casa} ({gc}/{max_giocate_sq}) | {trasf} ({gt}/{max_giocate_sq})")
        else:
            st.caption(f"Conteggio su `{es_reg}`: {casa} ({gc}/{max_giocate_sq}) | {trasf} ({gt}/{max_giocate_sq})")

        esiste_s, msg_dup_s = verifica_schedina_esistente([(casa, trasf, es_reg)])
        if esiste_s:
            st.error(f"🚫 Attenzione: {msg_dup_s}!")

        if st.button("✅ Registra Giocata Singola (Con Verifica Auto)"):
            if esiste_s:
                st.warning("Questa giocata singola è già salvata nelle tue schedine!")
            else:
                st.session_state.storico_squadre[k_casa] = gc + 1
                st.session_state.storico_squadre[k_trasf] = gt + 1
                st.session_state.registro_spese.append({
                    "Data": date.today(),
                    "Pagina": "Verifica Sisal",
                    "Descrizione": f"[Verifica Sisal] {casa} vs {trasf} ({es_reg} @ {q_reg:.2f})",
                    "Speso (€)": float(sp_reg),
                    "Vinto (€)": 0.0,
                    "Potenziale (€)": round(sp_reg * q_reg, 2),
                    "Stato": "⏳ In corso",
                    "Dettagli": f"{code_c}^{casa}^{trasf}^{es_reg}^"
                })
                salva_tutto_su_url()
                st.rerun()
# FINE FILE
