import streamlit as st
import pandas as pd
import numpy as np
import requests
from datetime import datetime, timezone, timedelta, date
from scipy.stats import poisson

st.set_page_config(page_title="Analisi Calcio & Value Bet", page_icon="⚽", layout="wide")

API_KEY = "306a06e3e43603976221f0ab8f93addd"
URL_CSV = "https://" + "www." + "football-data" + ".co.uk/mmz4281/"
URL_API = "https://" + "api." + "the-odds-api" + ".com/v4/sports/"

def carica_da_url():
    dati = {}
    raw = st.query_params.get("g", "")
    if raw:
        for p in raw.split(","):
            if ":" in p:
                k, v = p.split(":", 1)
                if k.strip() and v.strip().isdigit():
                    dati[k.strip()] = int(v.strip())
    return dati

def carica_spese_da_url():
    spese = []
    raw = st.query_params.get("s", "")
    if raw:
        for item in raw.split(";"):
            parti = item.split("|")
            if len(parti) == 4:
                try:
                    spese.append({
                        "Data": date.fromisoformat(parti[0]),
                        "Descrizione": parti[1],
                        "Speso (€)": float(parti[2]),
                        "Vinto (€)": float(parti[3])
                    })
                except Exception:
                    pass
    return spese

def salva_tutto_su_url():
    pulito = {k: v for k, v in st.session_state.storico_squadre.items() if v > 0}
    if pulito:
        st.query_params["g"] = ",".join([f"{k}:{v}" for k, v in pulito.items()])
    elif "g" in st.query_params:
        del st.query_params["g"]
    if st.session_state.registro_spese:
        righe_str = []
        for r in st.session_state.registro_spese:
            d_str = r["Data"].isoformat() if isinstance(r["Data"], date) else str(r["Data"])
            desc = str(r["Descrizione"]).replace("|", "-").replace(";", ",")
            righe_str.append(f"{d_str}|{desc}|{r['Speso (€)']:.2f}|{r['Vinto (€)']:.2f}")
        st.query_params["s"] = ";".join(righe_str)
    elif "s" in st.query_params:
        del st.query_params["s"]

if "storico_squadre" not in st.session_state:
    st.session_state.storico_squadre = carica_da_url()
if "registro_spese" not in st.session_state:
    st.session_state.registro_spese = carica_spese_da_url()
if "ultima_multipla" not in st.session_state:
    st.session_state.ultima_multipla = []
if "rem_api" not in st.session_state:
    st.session_state.rem_api = "N/D"
CAMPIONATI = {
    "Italia - Serie A": {"code": "I1", "odds": "soccer_italy_serie_a", "top": True},
    "Italia - Serie B": {"code": "I2", "odds": "soccer_italy_serie_b", "top": False},
    "Inghilterra - Premier League": {"code": "E0", "odds": "soccer_epl", "top": True},
    "Inghilterra - Championship": {"code": "E1", "odds": "soccer_efl_champ", "top": False},
    "Inghilterra - League One": {"code": "E2", "odds": "soccer_england_league1", "top": False},
    "Inghilterra - League Two": {"code": "E3", "odds": "soccer_england_league2", "top": False},
    "Spagna - La Liga": {"code": "SP1", "odds": "soccer_spain_la_liga", "top": True},
    "Spagna - Segunda": {"code": "SP2", "odds": "soccer_spain_segunda_division", "top": False},
    "Germania - Bundesliga": {"code": "D1", "odds": "soccer_germany_bundesliga", "top": True},
    "Germania - Bundesliga 2": {"code": "D2", "odds": "soccer_germany_bundesliga2", "top": False},
    "Francia - Ligue 1": {"code": "F1", "odds": "soccer_france_ligue_one", "top": True},
    "Olanda - Eredivisie": {"code": "N1", "odds": "soccer_netherlands_eredivisie", "top": True},
    "Portogallo - Liga Portugal": {"code": "P1", "odds": "soccer_portugal_primeira_liga", "top": False},
    "Belgio - Pro League": {"code": "B1", "odds": "soccer_belgium_first_div", "top": False},
    "Turchia - Super Lig": {"code": "T1", "odds": "soccer_turkey_super_league", "top": False}
}

MAPPA = {
    "Man United": "Manchester United", "Man City": "Manchester City", "Nott'm Forest": "Nottingham Forest",
    "Newcastle": "Newcastle United", "Wolves": "Wolverhampton Wanderers", "West Ham": "West Ham United",
    "Tottenham": "Tottenham Hotspur", "Brighton": "Brighton and Hove Albion", "Leicester": "Leicester City",
    "Leeds": "Leeds United", "Sheffield United": "Sheffield Utd", "Sheffield Weds": "Sheffield Wednesday",
    "West Brom": "West Bromwich Albion", "QPR": "Queens Park Rangers", "Inter": "Inter Milan",
    "Milan": "AC Milan", "Roma": "AS Roma", "Verona": "Hellas Verona", "Ath Madrid": "Atletico Madrid",
    "Ath Bilbao": "Athletic Bilbao", "Betis": "Real Betis", "Sociedad": "Real Sociedad",
    "Espanol": "Espanyol", "Celta": "Celta Vigo", "Vallecano": "Rayo Vallecano",
    "Bayern Munich": "Bayern Munchen", "Dortmund": "Borussia Dortmund", "Leverkusen": "Bayer Leverkusen",
    "M'gladbach": "Borussia Monchengladbach", "Ein Frankfurt": "Eintracht Frankfurt",
    "Mainz": "FSV Mainz 05", "Stuttgart": "VfB Stuttgart", "Paris SG": "Paris Saint Germain",
    "St Etienne": "Saint Etienne", "PSV Eindhoven": "PSV", "AZ Alkmaar": "AZ",
    "Sp Lisbon": "Sporting Lisbon", "FC Porto": "Porto"
}

def norm(n): return MAPPA.get(n, n).lower()

@st.cache_data(ttl=21600)
def carica_dati(code):
    for s in ["2627", "2526"]:
        try:
            df = pd.read_csv(f"{URL_CSV}{s}/{code}.csv")[['HomeTeam', 'AwayTeam', 'FTHG', 'FTAG']].dropna()
            if len(df) > 10: return df
        except Exception: continue
    return pd.DataFrame()

@st.cache_data(ttl=10800)
def scarica_quote(key):
    try:
        res = requests.get(f"{URL_API}{key}/odds/", params={"apiKey": API_KEY, "regions": "eu", "markets": "h2h,totals", "oddsFormat": "decimal"}, timeout=10)
        if res.status_code == 200:
            return res.json(), res.headers.get('x-requests-remaining', 'N/D')
        return [], f"HTTP {res.status_code}"
    except Exception as e: return [], str(e)

def calcola_prob(df, c, t):
    mc, mt = df['FTHG'].mean(), df['FTAG'].mean()
    pc, pt = df[df['HomeTeam'] == c], df[df['AwayTeam'] == t]
    ac = (pc['FTHG'].mean() / mc) if len(pc) > 0 else 1.0
    dc = (pc['FTAG'].mean() / mt) if len(pc) > 0 else 1.0
    at = (pt['FTAG'].mean() / mt) if len(pt) > 0 else 1.0
    dt = (pt['FTHG'].mean() / mc) if len(pt) > 0 else 1.0
    gac, gat = ac * dt * mc, at * dc * mt
    mat = np.outer([poisson.pmf(i, gac) for i in range(8)], [poisson.pmf(i, gat) for i in range(8)])
    p1, px, p2 = np.sum(np.tril(mat, -1))*100, np.sum(np.diag(mat))*100, np.sum(np.triu(mat, 1))*100
    pu25 = sum(mat[i, j] for i in range(8) for j in range(8) if i + j <= 2)*100
    png = (sum(mat[0, :]) + sum(mat[:, 0]) - mat[0, 0])*100
    pgg = 100.0 - png
    idx = np.unravel_index(np.argmax(mat), mat.shape)
    return {"gac": gac, "gat": gat, "1": p1, "X": px, "2": p2, "Over 2.5": 100-pu25, "Under 2.5": pu25, "Gol (GG)": pgg, "NoGol (NG)": png, "ris": f"{idx[0]}-{idx[1]}", "pr": mat[idx]*100}

def calcola_kelly(prob_pct, quota, budget):
    if budget <= 0 or quota <= 1.0 or prob_pct <= 0: return 0.0, 0.0
    p, b = prob_pct / 100.0, quota - 1.0
    kp = (b * p - (1.0 - p)) / b
    if kp <= 0: return 0.0, 0.0
    perc = min(kp * 0.25, 0.05)
    euro = round(budget * perc, 2)
    if 0 < euro < 1.0 and budget >= 1.0: euro = 1.0
    return euro, round(perc * 100, 1)
def estrai_q(ev):
    ha, aa = ev.get('home_team', '').lower(), ev.get('away_team', '').lower()
    bks = sorted(ev.get('bookmakers', []), key=lambda x: x.get('last_update', ''), reverse=True)
    agg = ""
    if bks and bks[0].get('last_update'):
        try: agg = (datetime.fromisoformat(bks[0]['last_update'].replace("Z", "+00:00")) + timedelta(hours=1)).strftime("%H:%M")
        except Exception: pass
    q1, qx, q2, qov, qun = [], [], [], [], []
    for b in bks[:5]:
        for m in b.get('markets', []):
            if m['key'] == 'h2h':
                for o in m['outcomes']:
                    if o['name'].lower() == ha: q1.append(o['price'])
                    elif o['name'].lower() == aa: q2.append(o['price'])
                    elif o['name'].lower() == 'draw': qx.append(o['price'])
            elif m['key'] == 'totals':
                for o in m['outcomes']:
                    if o.get('point') == 2.5:
                        if o['name'] == 'Over': qov.append(o['price'])
                        elif o['name'] == 'Under': qun.append(o['price'])
    return {"1": round(np.mean(q1), 2) if q1 else 0.0, "X": round(np.mean(qx), 2) if qx else 0.0, "2": round(np.mean(q2), 2) if q2 else 0.0, "Over 2.5": round(np.mean(qov), 2) if qov else 0.0, "Under 2.5": round(np.mean(qun), 2) if qun else 0.0, "Gol (GG)": 0.0, "NoGol (NG)": 0.0, "agg": agg}

def mostra_riepilogo_giocate(max_g):
    attivi = {k: v for k, v in st.session_state.storico_squadre.items() if v > 0}
    with st.expander(f"📋 Le tue giocate in memoria ({len(attivi)} squadre registrate)", expanded=False):
        if not attivi:
            st.caption("Nessuna giocata registrata finora.")
        else:
            righe_st = [{"Squadra": k, "Giocate": f"{v}/{max_g}", "Stato": "🛑 BLOCCATA" if v >= max_g else "✅ Disponibile"} for k, v in sorted(attivi.items(), key=lambda x: x[1], reverse=True)]
            st.dataframe(pd.DataFrame(righe_st), hide_index=True, use_container_width=True)

st.title("⚽ Analisi Calcio & Value Bet")

budget = st.sidebar.number_input("💰 Budget Iniziale (€)", min_value=1.0, value=100.0, step=10.0)
max_giocate_sq = st.sidebar.number_input("🛑 Max giocate per squadra", min_value=1, max_value=10, value=3, step=1)

st.sidebar.markdown("---")
st.sidebar.subheader("📋 Modifica Manuale Giocate")
st.sidebar.caption("Es: Inter: 2, Arsenal: 3")
testo_iniziale = ", ".join([f"{k}: {v}" for k, v in st.session_state.storico_squadre.items() if v > 0])
input_storico = st.sidebar.text_area("Conteggio:", value=testo_iniziale, height=80)

nuovo_storico = {}
for pezzo in input_storico.split(","):
    if ":" in pezzo:
        nome_s, num_s = pezzo.split(":", 1)
        nome_s = nome_s.strip()
        if nome_s and num_s.strip().isdigit():
            nuovo_storico[nome_s] = int(num_s.strip())
if nuovo_storico != st.session_state.storico_squadre:
    st.session_state.storico_squadre = nuovo_storico
    salva_tutto_su_url()

if st.sidebar.button("🗑️ Azzera Tutte le Giocate"):
    st.session_state.storico_squadre = {}
    salva_tutto_su_url()
    st.rerun()

if st.sidebar.button("🔄 Svuota Cache Quote"):
    st.cache_data.clear()
    st.sidebar.success("Cache svuotata!")

tab1, tab2, tab3, tab4 = st.tabs(["🔍 Verifica Sisal", "🤖 Multipla Auto", "🏆 Top Pronostici", "💶 Spese & Bilancio"])

with tab1:
    mostra_riepilogo_giocate(max_giocate_sq)
    st.subheader("Confronto Statistico con Quote Sisal / Bookmaker")
    camp = st.selectbox("Seleziona Campionato", list(CAMPIONATI.keys()))
    df_c = carica_dati(CAMPIONATI[camp]["code"])
    if not df_c.empty:
        sq = sorted(df_c['HomeTeam'].unique())
        c1, c2 = st.columns(2)
        casa = c1.selectbox("Squadra Casa", sq, index=0)
        trasf = c2.selectbox("Squadra Ospite", sq, index=1 if len(sq)>1 else 0)
        g_casa = st.session_state.storico_squadre.get(casa, 0)
        g_trasf = st.session_state.storico_squadre.get(trasf, 0)
        if g_casa >= max_giocate_sq or g_trasf >= max_giocate_sq:
            st.warning(f"⚠️ Limite raggiunto ({max_giocate_sq}): {casa} ({g_casa}/{max_giocate_sq}) | {trasf} ({g_trasf}/{max_giocate_sq})")
        else:
            st.caption(f"Conteggio attuale: {casa} ({g_casa}/{max_giocate_sq}) | {trasf} ({g_trasf}/{max_giocate_sq})")
        qc1, qc2, qc3, qc4, qc5 = st.columns(5)
        q_1 = qc1.number_input("Quota 1", min_value=0.0, step=0.05)
        q_x = qc2.number_input("Quota X", min_value=0.0, step=0.05)
        q_2 = qc3.number_input("Quota 2", min_value=0.0, step=0.05)
        q_ov = qc4.number_input("Over 2.5", min_value=0.0, step=0.05)
        q_un = qc5.number_input("Under 2.5", min_value=0.0, step=0.05)
        qg1, qg2, _ = st.columns([1, 1, 3])
        q_gg = qg1.number_input("Gol (GG)", min_value=0.0, step=0.05)
        q_ng = qg2.number_input("NoGol (NG)", min_value=0.0, step=0.05)
        col_b1, col_b2 = st.columns(2)
        if col_b1.button("Calcola Probabilità e Verifica Quote", type="primary"):
            if casa == trasf:
                st.error("Seleziona due squadre diverse!")
            else:
                res = calcola_prob(df_c, casa, trasf)
                st.info(f"Gol Attesi: {casa} {res['gac']:.2f} - {res['gat']:.2f} {trasf} | Risultato Esatto: {res['ris']} ({res['pr']:.1f}%)")
                righe = []
                for nm, pm, qb in [("Segno 1", res["1"], q_1), ("Segno X", res["X"], q_x), ("Segno 2", res["2"], q_2), ("Over 2.5", res["Over 2.5"], q_ov), ("Under 2.5", res["Under 2.5"], q_un), ("Gol (GG)", res["Gol (GG)"], q_gg), ("NoGol (NG)", res["NoGol (NG)"], q_ng)]:
                    pq_book = round((1/qb)*100, 1) if qb > 1.0 else 0.0
                    diff = round(pm - pq_book, 1) if qb > 1.0 else 0.0
                    euro, perc = calcola_kelly(pm, qb, budget) if (qb > 1.0 and diff > 0) else (0.0, 0.0)
                    righe.append({"Mercato": nm, "Tua Prob. (%)": f"{pm:.1f}%", "Quota Equa": f"{100/pm:.2f}" if pm > 0 else "-", "Quota Sisal": f"{qb:.2f}" if qb > 1.0 else "-", "Prob. Sisal (%)": f"{pq_book:.1f}%" if qb > 1.0 else "-", "Vantaggio": f"{diff:+.1f}%" if qb > 1.0 else "-", "Puntata Consigliata": f"{euro:.2f} € ({perc}%)" if euro > 0 else "Non giocare"})
                st.table(pd.DataFrame(righe))
        if col_b2.button("✅ Registra Giocata su queste 2 Squadre (+1)"):
            st.session_state.storico_squadre[casa] = g_casa + 1
            st.session_state.storico_squadre[trasf] = g_trasf + 1
            salva_tutto_su_url()
            st.rerun()
with tab2:
    mostra_riepilogo_giocate(max_giocate_sq)
    st.subheader("Generatore Multipla Auto-Bilanciata & Modificabile")
    oggi = (datetime.now(timezone.utc) + timedelta(hours=1)).date()
    d1_col, d2_col = st.columns(2)
    d_da = d1_col.date_input("Dal giorno", value=oggi, key="m_da")
    d_a = d2_col.date_input("Al giorno", value=oggi + timedelta(days=7), key="m_a")
    s1, s2, s3 = st.columns(3)
    min_pq = s1.slider("Prob. Min Quota %", 30, 85, 55, 5)
    min_pm = s2.slider("Prob. Min Tua %", 45, 90, 65, 5)
    target_pcomb = s3.slider("Prob. Combinata Min % (Auto N. Partite)", 15, 70, 35, 5)
    solo_top = st.checkbox("Scansiona solo Top 6 Campionati (risparmia crediti API)", value=True)
    if st.button("🚀 Genera Multipla Ottimizzata", type="primary"):
        with st.spinner("Analisi partite..."):
            cand, rem_u = [], "N/D"
            for nc, inf in CAMPIONATI.items():
                if solo_top and not inf["top"]: continue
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
                        if st.session_state.storico_squadre.get(cc, 0) >= max_giocate_sq or st.session_state.storico_squadre.get(tc, 0) >= max_giocate_sq: continue
                        res, qev = calcola_prob(df, cc, tc), estrai_q(ev)
                        ms, best_sc = None, -999
                        for sg in ["1", "X", "2", "Over 2.5", "Under 2.5"]:
                            q, p = qev[sg], res[sg]
                            if q > 1.05:
                                pq, ev_v = (1/q)*100, ((p/100)*q - 1)*100
                                if pq >= min_pq and p >= min_pm and p > pq:
                                    sc = p + (ev_v * 0.5)
                                    if sc > best_sc:
                                        best_sc = sc
                                        ms = {"Gioca": True, "Data": d_ora, "Campionato": nc, "Partita": f"{cc} vs {tc}", "casa": cc, "trasf": tc, "Esito": f"Segno {sg}" if sg in ["1","X","2"] else sg, "Quota": float(q), "Tua Prob.": f"{p:.1f}%", "p_num": float(p)}
                        if ms: cand.append(ms)
            if not cand:
                st.warning("Nessuna partita disponibile.")
                st.session_state.ultima_multipla = []
            else:
                cand.sort(key=lambda x: x["p_num"], reverse=True)
                sel, qt, pc = [], 1.0, 1.0
                conteggio_temp = dict(st.session_state.storico_squadre)
                for it in cand:
                    c_nome, t_nome = it["casa"], it["trasf"]
                    if conteggio_temp.get(c_nome, 0) >= max_giocate_sq or conteggio_temp.get(t_nome, 0) >= max_giocate_sq: continue
                    npc, nqt = pc * (it["p_num"] / 100.0), qt * it["Quota"]
                    if npc >= (target_pcomb / 100.0) and (npc * 100) > (100 / nqt):
                        sel.append(it); qt, pc = nqt, npc
                        conteggio_temp[c_nome] = conteggio_temp.get(c_nome, 0) + 1
                        conteggio_temp[t_nome] = conteggio_temp.get(t_nome, 0) + 1
                    else:
                        if not sel:
                            sel.append(it); qt, pc = nqt, npc
                            conteggio_temp[c_nome] = conteggio_temp.get(c_nome, 0) + 1
                            conteggio_temp[t_nome] = conteggio_temp.get(t_nome, 0) + 1
                        break
                st.session_state.ultima_multipla = sel
                st.session_state.rem_api = rem_u

    if st.session_state.ultima_multipla:
        st.info(f"✏️ Modifica quote o deseleziona partite | Crediti API: **{st.session_state.rem_api}**")
        df_edit = pd.DataFrame(st.session_state.ultima_multipla)
        edited_df = st.data_editor(
            df_edit[["Gioca", "Data", "Campionato", "Partita", "Esito", "Quota", "Tua Prob."]],
            column_config={"Gioca": st.column_config.CheckboxColumn("Gioca", default=True), "Quota": st.column_config.NumberColumn("Quota", min_value=1.01, max_value=50.0, step=0.01, format="%.2f")},
            disabled=["Data", "Campionato", "Partita", "Esito", "Tua Prob."], hide_index=True, use_container_width=True
        )
        attive = edited_df[edited_df["Gioca"] == True]
        if len(attive) > 0:
            qt, pc, part_confermate = 1.0, 1.0, []
            for idx, row in attive.iterrows():
                qt *= float(row["Quota"])
                pc *= (float(df_edit.loc[idx, "p_num"]) / 100.0)
                part_confermate.append(df_edit.loc[idx].to_dict())
            pit = (1 / qt) * 100
            euro_m, perc_m = calcola_kelly(pc * 100, qt, budget)
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Quota Totale", f"{qt:.2f}", f"Prob. Quota: {pit:.1f}%")
            m2.metric("Tua Prob. Combinata", f"{pc*100:.1f}%", f"{pc*100-pit:+.1f}% vs Quota")
            m3.metric("Puntata Consigliata", f"{euro_m:.2f} €", f"{perc_m}% del budget")
            m4.metric("Vincita Potenziale", f"{euro_m*qt:.2f} €", f"Netto: +{(euro_m*qt)-euro_m:.2f} €")
            if st.button("📌 Conferma Schedina (+1 Squadre e Registra Spesa)"):
                for it in part_confermate:
                    st.session_state.storico_squadre[it["casa"]] = st.session_state.storico_squadre.get(it["casa"], 0) + 1
                    st.session_state.storico_squadre[it["trasf"]] = st.session_state.storico_squadre.get(it["trasf"], 0) + 1
                st.session_state.registro_spese.append({"Data": date.today(), "Descrizione": f"Multipla {len(part_confermate)} eventi (Q.{qt:.2f})", "Speso (€)": float(euro_m), "Vinto (€)": 0.0})
                salva_tutto_su_url()
                st.session_state.ultima_multipla = []
                st.rerun()
        else:
            st.warning("Spunta almeno una casella 'Gioca'.")
with tab3:
    mostra_riepilogo_giocate(max_giocate_sq)
    st.subheader("🏆 Migliori Pronostici dei Maggiori Campionati Europei")
    top_camps = {k: v for k, v in CAMPIONATI.items() if v["top"]}
    f1, f2, f3 = st.columns(3)
    filtro_camp = f1.selectbox("Filtra Campionato", ["Tutti i Top 6"] + list(top_camps.keys()))
    filtro_merc = f2.selectbox("Filtra Mercato", ["Tutti i mercati", "Solo 1X2", "Solo Over/Under 2.5", "Solo Gol/NoGol"])
    giorni_avanti = f3.slider("Prossimi giorni", 1, 14, 7)
    if st.button("📊 Mostra Migliori Pronostici Top Campionati", type="primary"):
        with st.spinner("Elaborazione classifiche..."):
            oggi_dt = datetime.now(timezone.utc) + timedelta(hours=1)
            limite_dt = oggi_dt + timedelta(days=giorni_avanti)
            lista_pronostici, rem_u = [], "N/D"
            for nc, inf in top_camps.items():
                if filtro_camp != "Tutti i Top 6" and nc != filtro_camp: continue
                df = carica_dati(inf["code"])
                if len(df) < 10: continue
                sqs = df['HomeTeam'].unique()
                dati_o, rem = scarica_quote(inf["odds"])
                if str(rem).isdigit(): rem_u = rem
                for ev in dati_o:
                    try:
                        dt_it = datetime.fromisoformat(ev.get('commence_time', '').replace("Z", "+00:00")) + timedelta(hours=1)
                        if not (oggi_dt <= dt_it <= limite_dt): continue
                        d_ora = dt_it.strftime("%d/%m %H:%M")
                    except Exception: continue
                    ha, aa = ev.get('home_team', '').lower(), ev.get('away_team', '').lower()
                    cc = next((s for s in sqs if norm(s) in ha or ha in norm(s)), None)
                    tc = next((s for s in sqs if norm(s) in aa or aa in norm(s)), None)
                    if cc and tc and cc != tc:
                        gc, gt = st.session_state.storico_squadre.get(cc, 0), st.session_state.storico_squadre.get(tc, 0)
                        if gc >= max_giocate_sq or gt >= max_giocate_sq: continue
                        res, qev = calcola_prob(df, cc, tc), estrai_q(ev)
                        if filtro_merc == "Solo 1X2": mercati_ok = ["1", "X", "2"]
                        elif filtro_merc == "Solo Over/Under 2.5": mercati_ok = ["Over 2.5", "Under 2.5"]
                        elif filtro_merc == "Solo Gol/NoGol": mercati_ok = ["Gol (GG)", "NoGol (NG)"]
                        else: mercati_ok = ["1", "X", "2", "Over 2.5", "Under 2.5", "Gol (GG)", "NoGol (NG)"]
                        miglior_sg = max(mercati_ok, key=lambda m: res[m])
                        prob_max, q_book = res[miglior_sg], qev[miglior_sg]
                        ev_val = ((prob_max / 100.0) * q_book - 1) * 100 if q_book > 1.0 else 0.0
                        lista_pronostici.append({"Seleziona": True, "Data": d_ora, "Campionato": nc.split(" - ")[1], "Partita": f"{cc} vs {tc}", "casa": cc, "trasf": tc, "Giocate": f"{gc}/{max_giocate_sq} - {gt}/{max_giocate_sq}", "Pronostico": f"Segno {miglior_sg}" if miglior_sg in ["1", "X", "2"] else miglior_sg, "Prob.": f"{prob_max:.1f}%", "p_ord": prob_max, "Q. Equa": f"{100/prob_max:.2f}", "Q. Book": f"{q_book:.2f}" if q_book > 1.0 else "N/D", "EV": f"{ev_val:+.1f}%" if q_book > 1.0 else "-"})
            lista_pronostici.sort(key=lambda x: x["p_ord"], reverse=True)
            st.session_state["pronostici_top"] = lista_pronostici
            st.session_state["rem_top"] = rem_u

    if st.session_state.get("pronostici_top"):
        lista_p = st.session_state["pronostici_top"]
        st.success(f"Trovati {len(lista_p)} pronostici | Crediti API: {st.session_state.get('rem_top', 'N/D')}")
        df_top = pd.DataFrame(lista_p)
        edited_top = st.data_editor(df_top[["Seleziona", "Data", "Campionato", "Partita", "Giocate", "Pronostico", "Prob.", "Q. Equa", "Q. Book", "EV"]], column_config={"Seleziona": st.column_config.CheckboxColumn("Seleziona", default=True)}, disabled=["Data", "Campionato", "Partita", "Giocate", "Pronostico", "Prob.", "Q. Equa", "Q. Book", "EV"], hide_index=True, use_container_width=True, key="editor_top")
        selezionate_top = edited_top[edited_top["Seleziona"] == True]
        if len(selezionate_top) > 0 and st.button("📌 Registra Giocate Selezionate (+1)", key="reg_top"):
            for idx in selezionate_top.index:
                c_n, t_n = df_top.loc[idx, "casa"], df_top.loc[idx, "trasf"]
                st.session_state.storico_squadre[c_n] = st.session_state.storico_squadre.get(c_n, 0) + 1
                st.session_state.storico_squadre[t_n] = st.session_state.storico_squadre.get(t_n, 0) + 1
            salva_tutto_su_url()
            st.session_state["pronostici_top"] = []
            st.rerun()

with tab4:
    st.subheader("💶 Registro Spese & Bilancio Giocate")
    with st.form("nuova_spesa", clear_on_submit=True):
        sp1, sp2, sp3, sp4 = st.columns(4)
        sp_data = sp1.date_input("Data giocata", value=date.today())
        sp_desc = sp2.text_input("Descrizione (es. Multipla Serie A)", value="Giocata Calcio")
        sp_euro = sp3.number_input("Speso (€)", min_value=0.0, value=5.0, step=1.0)
        sp_vinto = sp4.number_input("Vinto (€)", min_value=0.0, value=0.0, step=1.0)
        if st.form_submit_button("➕ Aggiungi al Registro"):
            st.session_state.registro_spese.append({"Data": sp_data, "Descrizione": sp_desc, "Speso (€)": float(sp_euro), "Vinto (€)": float(sp_vinto)})
            salva_tutto_su_url()
            st.rerun()

    st.markdown("---")
    tipo_filtro = st.radio("Periodo di calcolo bilancio:", ["Dall'inizio (Totale)", "Da data a data specifica"], horizontal=True)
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
        tot_speso = df_filtrato["Speso (€)"].sum()
        tot_vinto = df_filtrato["Vinto (€)"].sum()
        netto = tot_vinto - tot_speso
        k1, k2, k3 = st.columns(3)
        k1.metric("Totale Speso", f"{tot_speso:.2f} €")
        k2.metric("Totale Incassato", f"{tot_vinto:.2f} €")
        k3.metric("Bilancio Netto", f"{netto:+.2f} €", delta=f"{netto:+.2f} €")
        st.caption("Modifica importi vinti o elimina righe direttamente nella tabella:")
        df_sp_edit = st.data_editor(df_filtrato, num_rows="dynamic", use_container_width=True, key="editor_spese")
        if st.button("💾 Salva Modifiche Tabella Spese"):
            if tipo_filtro == "Dall'inizio (Totale)":
                st.session_state.registro_spese = df_sp_edit.to_dict("records")
            else:
                altre = df_sp[(df_sp["Data"] < sp_da) | (df_sp["Data"] > sp_a)]
                st.session_state.registro_spese = pd.concat([altre, df_sp_edit], ignore_index=True).to_dict("records")
            salva_tutto_su_url()
            st.success("Registro spese salvato!")
            st.rerun()
    else:
        st.info("Nessuna spesa registrata finora. Usa il modulo qui sopra per inserire la tua prima giocata!")
