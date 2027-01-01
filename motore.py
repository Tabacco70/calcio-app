import streamlit as st
import pandas as pd
import numpy as np
import requests
import base64
import json
from datetime import datetime, timezone, timedelta, date
from scipy.stats import poisson

DEFAULT_API_KEY = "306a06e3e43603976221f0ab8f93addd"
URL_CSV = "https://" + "www." + "football-data" + ".co.uk/mmz4281/"
URL_API = "https://" + "api." + "the-odds-api" + ".com/v4/sports/"
URL_GH_API = "https://" + "api." + "github" + ".com/repos/"
GITHUB_REPO = "Tabacco70/calcio-app"
GITHUB_FILE = "dati_salvati.json"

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

def get_lista_chiavi_api():
    chiavi = st.session_state.get("api_keys_list")
    if not isinstance(chiavi, list) or not chiavi:
        chiavi = [DEFAULT_API_KEY]
        st.session_state["api_keys_list"] = chiavi
    return chiavi

def get_chiave_api_attiva():
    chiavi = get_lista_chiavi_api()
    idx = int(st.session_state.get("api_key_idx", 0))
    if idx < 0 or idx >= len(chiavi):
        idx = 0
        st.session_state["api_key_idx"] = 0
    return chiavi[idx]

def get_crediti_totali():
    mappa_c = st.session_state.get("crediti_per_chiave") or {}
    chiavi = get_lista_chiavi_api()
    tot = 0
    trovato_almeno_uno = False
    for k in chiavi:
        suf = k[-5:]
        if suf in mappa_c and str(mappa_c[suf]).isdigit():
            tot += int(mappa_c[suf])
            trovato_almeno_uno = True
    return str(tot) if trovato_almeno_uno else str(st.session_state.get("rem_api", "N/D"))

def chiave_giocata(squadra, esito):
    es_clean = esito if esito.startswith("Segno ") or esito in ("Over 2.5", "Under 2.5", "Gol (GG)", "NoGol (NG)") else f"Segno {esito}"
    return f"{squadra} ({es_clean})"

def verifica_schedina_esistente(lista_eventi_nuovi):
    if not lista_eventi_nuovi: return False, ""
    set_nuovo = set((c.strip().lower(), t.strip().lower(), e.strip().lower()) for c, t, e in lista_eventi_nuovi)
    for r in st.session_state.registro_spese:
        if r.get("Stato") == "❌ PERSA": continue
        dett = str(r.get("Dettagli", "")).strip()
        if not dett: continue
        set_salvato = set()
        for ev in dett.split("~"):
            parti = ev.split("^")
            if len(parti) >= 4: set_salvato.add((parti[1].strip().lower(), parti[2].strip().lower(), parti[3].strip().lower()))
        if set_nuovo == set_salvato:
            return True, f"Schedina identica già salvata il {r.get('Data')} ({r.get('Stato', 'In corso')})"
    return False, ""

def estrai_singole_gia_giocate():
    gia_giocate = set()
    for r in st.session_state.registro_spese:
        if r.get("Stato") == "❌ PERSA": continue
        dett = str(r.get("Dettagli", "")).strip()
        if dett:
            for ev in dett.split("~"):
                parti = ev.split("^")
                if len(parti) >= 4: gia_giocate.add((parti[1].strip().lower(), parti[2].strip().lower(), parti[3].strip().lower()))
    return gia_giocate
def _leggi_github():
    token = st.secrets.get("GITHUB_TOKEN", "")
    if not token: return None, None
    url = f"{URL_GH_API}{GITHUB_REPO}/contents/{GITHUB_FILE}"
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}
    try:
        res = requests.get(url, headers=headers, timeout=8)
        if res.status_code == 200:
            dati_b64 = res.json().get("content", "")
            sha = res.json().get("sha", "")
            return json.loads(base64.b64decode(dati_b64).decode("utf-8")), sha
    except:
        pass
    return None, None

def verifica_crediti_gratuiti():
    chiavi = get_lista_chiavi_api()
    mappa_c = st.session_state.get("crediti_per_chiave") or {}
    nuovo_idx_attivo = None

    for idx, k in enumerate(chiavi):
        suf = k[-5:]
        try:
            res = requests.get(
                f"{URL_API}soccer_italy_serie_a/odds/",
                params={"apiKey": k, "regions": "eu", "markets": "h2h", "oddsFormat": "decimal"},
                timeout=8
            )
            rem = res.headers.get("x-requests-remaining", "")
            if res.status_code == 200 and str(rem).isdigit():
                mappa_c[suf] = int(rem)
                if int(rem) > 0 and nuovo_idx_attivo is None:
                    nuovo_idx_attivo = idx
            elif res.status_code in (401, 429):
                mappa_c[suf] = 0
        except:
            pass

    st.session_state["crediti_per_chiave"] = mappa_c
    if nuovo_idx_attivo is not None:
        st.session_state["api_key_idx"] = nuovo_idx_attivo
    tot_str = get_crediti_totali()
    st.session_state["rem_api"] = tot_str
    return tot_str

def carica_da_url():
    dati_gh, _ = _leggi_github()
    if dati_gh:
        if "budget" in dati_gh:
            st.session_state["budget_salvato"] = float(dati_gh["budget"])
        if "max_g" in dati_gh:
            st.session_state["max_g_salvato"] = int(dati_gh["max_g"])
        if "api_keys" in dati_gh and isinstance(dati_gh["api_keys"], list) and dati_gh["api_keys"]:
            st.session_state["api_keys_list"] = dati_gh["api_keys"]
        if "api_key_idx" in dati_gh:
            st.session_state["api_key_idx"] = int(dati_gh["api_key_idx"])
        if "crediti_per_chiave" in dati_gh and isinstance(dati_gh["crediti_per_chiave"], dict):
            st.session_state["crediti_per_chiave"] = dati_gh["crediti_per_chiave"]
        if "rem_api" in dati_gh and str(dati_gh["rem_api"]).isdigit():
            st.session_state["rem_api"] = str(dati_gh["rem_api"])
        if "risultati_manuali" in dati_gh and isinstance(dati_gh["risultati_manuali"], dict):
            st.session_state["risultati_manuali_match"] = dati_gh["risultati_manuali"]
        if "squadre" in dati_gh:
            return dati_gh["squadre"]
    return {}

def carica_spese_da_url():
    dati_gh, _ = _leggi_github()
    if dati_gh and "spese" in dati_gh:
        spese = []
        for item in dati_gh["spese"]:
            copia = dict(item)
            if "Data" in copia:
                try: copia["Data"] = date.fromisoformat(str(copia["Data"]))
                except: copia["Data"] = date.today()
            spese.append(copia)
        return spese
    return []

def salva_tutto_su_url():
    pulito = {k: v for k, v in st.session_state.storico_squadre.items() if v > 0}
    ris_man = st.session_state.get("risultati_manuali_match") or {}
    chiavi_api = get_lista_chiavi_api()
    idx_api = int(st.session_state.get("api_key_idx", 0))
    mappa_c = st.session_state.get("crediti_per_chiave") or {}
    b_val = float(st.session_state.get("budget_salvato", 100.0))
    m_val = int(st.session_state.get("max_g_salvato", 3))
    rem_val = get_crediti_totali()

    spese_ser = []
    if st.session_state.registro_spese:
        for r in st.session_state.registro_spese:
            d_str = r["Data"].isoformat() if isinstance(r["Data"], date) else str(r["Data"])
            copia = dict(r)
            copia["Data"] = d_str
            spese_ser.append(copia)

    token = st.secrets.get("GITHUB_TOKEN", "")
    if token:
        _, sha = _leggi_github()
        url = f"{URL_GH_API}{GITHUB_REPO}/contents/{GITHUB_FILE}"
        headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}
        payload_json = json.dumps({
            "budget": b_val,
            "max_g": m_val,
            "api_keys": chiavi_api,
            "api_key_idx": idx_api,
            "crediti_per_chiave": mappa_c,
            "rem_api": rem_val,
            "squadre": pulito,
            "risultati_manuali": ris_man,
            "spese": spese_ser
        }, ensure_ascii=False, indent=2)
        body = {"message": "Auto-save dati app", "content": base64.b64encode(payload_json.encode("utf-8")).decode("utf-8")}
        if sha: body["sha"] = sha
        try: requests.put(url, headers=headers, json=body, timeout=8)
        except: pass
@st.cache_data(ttl=21600)
def carica_dati(code):
    for s in ("2627", "2526"):
        try:
            df = pd.read_csv(f"{URL_CSV}{s}/{code}.csv")
            cols = [c for c in ('Date', 'HomeTeam', 'AwayTeam', 'FTHG', 'FTAG') if c in df.columns]
            df = df[cols].dropna()
            if len(df) > 10: return df
        except: continue
    return pd.DataFrame()

@st.cache_data(ttl=10800)
def _scarica_quote_con_chiave(key, api_key):
    try:
        res = requests.get(f"{URL_API}{key}/odds/", params={"apiKey": api_key, "regions": "eu", "markets": "h2h,totals", "oddsFormat": "decimal"}, timeout=10)
        if res.status_code == 200:
            return res.json(), res.headers.get('x-requests-remaining', 'N/D'), 200
        return [], f"HTTP {res.status_code}", res.status_code
    except Exception as e:
        return [], str(e), 0

def scarica_quote(key):
    chiavi = get_lista_chiavi_api()
    mappa_c = st.session_state.get("crediti_per_chiave") or {}
    idx_corrente = int(st.session_state.get("api_key_idx", 0))
    if idx_corrente >= len(chiavi): idx_corrente = 0

    ultimo_msg = "N/D"
    for idx in range(idx_corrente, len(chiavi)):
        suf = chiavi[idx][-5:]
        dati, rem, status = _scarica_quote_con_chiave(key, chiavi[idx])
        ultimo_msg = rem
        if status == 200:
            if str(rem).isdigit():
                mappa_c[suf] = int(rem)
                st.session_state["crediti_per_chiave"] = mappa_c
            if idx != idx_corrente:
                st.session_state["api_key_idx"] = idx
            if str(rem).isdigit() and int(rem) <= 0 and (idx + 1) < len(chiavi):
                st.session_state["api_key_idx"] = idx + 1
            tot_c = get_crediti_totali()
            st.session_state["rem_api"] = tot_c
            salva_tutto_su_url()
            return dati, tot_c
        if status in (401, 429):
            mappa_c[suf] = 0
            st.session_state["crediti_per_chiave"] = mappa_c
            continue
        break
    return [], ultimo_msg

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
    idx = np.unravel_index(np.argmax(mat), mat.shape)
    return {"gac": gac, "gat": gat, "1": p1, "X": px, "2": p2, "Over 2.5": 100-pu25, "Under 2.5": pu25, "Gol (GG)": 100.0-png, "NoGol (NG)": png, "ris": f"{idx[0]}-{idx[1]}", "pr": mat[idx]*100}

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
        except: pass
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
    with st.expander(f"📋 Squadre & Esiti più giocati ({len(attivi)} voci)", expanded=False):
        if not attivi:
            st.caption("Nessuna giocata registrata finora.")
        else:
            ordinati = sorted(attivi.items(), key=lambda x: x[1], reverse=True)
            righe_st = []
            for pos, (k, v) in enumerate(ordinati, 1):
                medaglia = "🥇 " if pos == 1 else ("🥈 " if pos == 2 else ("🥉 " if pos == 3 else f"{pos}. "))
                righe_st.append({"Squadra (Esito)": f"{medaglia}{k}", "Volte": f"{v}/{max_g}", "Stato": "🛑 BLOCCATA" if v >= max_g else "✅ Disponibile"})
            st.dataframe(pd.DataFrame(righe_st), hide_index=True, use_container_width=True)
