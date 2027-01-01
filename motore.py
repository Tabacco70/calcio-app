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
    b_val = float(st.session_state.get("budget_salvato", 100.0))
    m_val = int(st.session_state.get("max_g_salvato", 3))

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
            "squadre": pulito,
            "risultati_manuali": ris_man,
            "spese": spese_ser
        }, ensure_ascii=False, indent=2)
        body = {"message": "Auto-save dati app", "content": base64.b64encode(payload_json.encode("utf-8")).decode("utf-8")}
        if sha: body["sha"] = sha
        try: requests.put(url, headers=headers, json=body, timeout=8)
        except: pass
