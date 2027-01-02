import streamlit as st
import pandas as pd
import requests
from datetime import timedelta
from motore import URL_API, CAMPIONATI, norm, carica_dati, chiave_giocata, get_chiave_api_attiva, salva_tutto_su_url

COPPE_EXTRA = (
    "soccer_fa_cup", "soccer_england_efl_cup", "soccer_spain_copa_del_rey",
    "soccer_italy_coppa_italia", "soccer_uefa_champs_league", "soccer_uefa_europa_league"
)

def chiave_match(casa, trasf):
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

def valuta_gol(hg, ag, esito):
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
    km = chiave_match(casa, trasf)
    if km in ris_man:
        hg, ag = ris_man[km]
        return valuta_gol(int(hg), int(ag), esito)

    codici = [code_camp] + [v["code"] for v in CAMPIONATI.values() if v["code"] != code_camp]
    for cd in codici:
        df = carica_dati(cd)
        if df.empty: continue
        m = df[(df['HomeTeam'].str.strip().str.lower() == casa.strip().lower()) & (df['AwayTeam'].str.strip().str.lower() == trasf.strip().lower())]
        if len(m) > 0:
            riga = m.iloc[-1]
            if 'Date' in df.columns:
                try:
                    dt_p = pd.to_datetime(str(riga['Date']).strip(), dayfirst=True, errors='coerce')
                    if pd.notna(dt_p) and dt_p.date() < (data_giocata - timedelta(days=1)):
                        continue
                except:
                    pass
            return valuta_gol(int(riga['FTHG']), int(riga['FTAG']), esito)

    keys_api = [v["odds"] for v in CAMPIONATI.values() if v["code"] == code_camp] + list(COPPE_EXTRA) + [v["odds"] for v in CAMPIONATI.values()]
    nc, nt = norm(casa), norm(trasf)
    chiave_att = get_chiave_api_attiva()
    for sk in dict.fromkeys(keys_api):
        for ev in _scarica_risultati_api(sk, chiave_att):
            if not ev.get("completed"): continue
            ha, aa = ev.get("home_team", "").lower(), ev.get("away_team", "").lower()
            if (nc in ha or ha in nc) and (nt in aa or aa in nt):
                hg, ag = None, None
                for sc in (ev.get("scores") or []):
                    if sc.get("name", "").lower() == ha: hg = int(sc.get("score", 0))
                    elif sc.get("name", "").lower() == aa: ag = int(sc.get("score", 0))
                if hg is not None and ag is not None:
                    return valuta_gol(hg, ag, esito)
    return "IN_CORSO", ""

def riapri_schedine_con_partita(chiave_m):
    for r in st.session_state.registro_spese:
        dett = str(r.get("Dettagli", "")).strip()
        if not dett: continue
        contiene, voci = False, []
        for ev in dett.split("~"):
            parti = ev.split("^")
            if len(parti) >= 4:
                voci.append((parti[1], parti[2], parti[3]))
                if chiave_match(parti[1], parti[2]) == chiave_m:
                    contiene = True
        if contiene and r.get("Stato") in ("✅ VINTA", "❌ PERSA"):
            if r.get("Stato") == "❌ PERSA" and not str(r.get("Descrizione", "")).startswith("[Sistema"):
                for c_n, t_n, es_n in voci:
                    kc, kt = chiave_giocata(c_n, es_n), chiave_giocata(t_n, es_n)
                    st.session_state.storico_squadre[kc] = st.session_state.storico_squadre.get(kc, 0) + 1
                    st.session_state.storico_squadre[kt] = st.session_state.storico_squadre.get(kt, 0) + 1
            r["Stato"], r["Vinto (€)"] = "⏳ In corso", 0.0

def controlla_tutte_le_giocate():
    st.cache_data.clear()
    aggiornate = 0
    for r in st.session_state.registro_spese:
        dett = str(r.get("Dettagli", "")).strip()
        if not dett or r.get("Stato") in ("✅ VINTA", "❌ PERSA"): continue
        stati_ev, voci = [], []
        for ev in dett.split("~"):
            parti = ev.split("^")
            if len(parti) >= 4:
                voci.append((parti[1], parti[2], parti[3]))
                st_s, _ = verifica_esito_singolo(parti[0], parti[1], parti[2], parti[3], r["Data"])
                stati_ev.append(st_s)
        if not stati_ev: continue
        if "PERSA" in stati_ev:
            r["Stato"], r["Vinto (€)"] = "❌ PERSA", 0.0
            if not str(r.get("Descrizione", "")).startswith("[Sistema"):
                for c_n, t_n, es_n in voci:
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
