import streamlit as st
import json
from datetime import date
from motore import get_lista_chiavi_api, salva_tutto_su_url

def mostra_sidebar():
    chiavi = get_lista_chiavi_api()
    idx_attiva = int(st.session_state.get("api_key_idx", 0))
    if idx_attiva >= len(chiavi):
        idx_attiva = 0
        st.session_state["api_key_idx"] = 0

    with st.sidebar:
        st.header("🔑 Chiavi API (Automatiche)")
        st.info(f"In uso: **Chiave #{idx_attiva + 1} di {len(chiavi)}** (`...{chiavi[idx_attiva][-5:]}`)")
        st.caption("Quando la chiave attuale finisce i crediti, l'app passa da sola alla successiva.")

        with st.expander("➕ Aggiungi / Gestisci Chiavi API", expanded=False):
            nuova_k = st.text_input("Incolla nuova API Key:", placeholder="Es. a1b2c3d4e5f6...", key="in_new_apikey")
            if st.button("💾 Salva Nuova Chiave", key="btn_add_apikey"):
                k_clean = nuova_k.strip()
                if len(k_clean) >= 10:
                    if k_clean not in chiavi:
                        chiavi.append(k_clean)
                        st.session_state["api_keys_list"] = chiavi
                        st.cache_data.clear()
                        salva_tutto_su_url()
                        st.success(f"Chiave #{len(chiavi)} aggiunta in coda!")
                        st.rerun()
                    else:
                        st.info("Questa chiave è già presente in elenco.")
                else:
                    st.warning("Inserisci una chiave API valida.")

            mappa_c = st.session_state.get("crediti_per_chiave") or {}
            if len(chiavi) >= 1:
                st.markdown("**Elenco chiavi caricate:**")
                for i, k in enumerate(chiavi):
                    suf = k[-5:]
                    cred_k = mappa_c.get(suf, "N/D")
                    stato_k = "🟢 Attiva" if i == idx_attiva else ("✅ In coda" if i > idx_attiva else "🔴 Esaurita")
                    st.caption(f"{i+1}. `...{suf}` — {stato_k} (**{cred_k} crediti**)")
                if len(chiavi) > 1 and st.button("🔄 Azzera e riparti dalla Chiave #1", key="btn_reset_apikey"):
                    st.session_state["api_key_idx"] = 0
                    st.cache_data.clear()
                    salva_tutto_su_url()
                    st.rerun()

        st.markdown("---")
        st.header("💰 Saldo Conto Gioco")
        tot_speso_c = sum(float(r.get("Speso (€)", 0.0)) for r in st.session_state.registro_spese)
        tot_vinto_c = sum(float(r.get("Vinto (€)", 0.0)) for r in st.session_state.registro_spese)
        netto_storico = round(tot_vinto_c - tot_speso_c, 2)

        b_corr = float(st.session_state.get("budget_salvato", 100.0))
        saldo_attuale_reale = round(b_corr + netto_storico, 2)

        with st.form("form_aggiorna_saldo"):
            nuovo_saldo = st.number_input(
                "💳 Saldo Attuale Conto (€):",
                value=saldo_attuale_reale,
                step=5.0,
                format="%.2f"
            )
            salva_s_btn = st.form_submit_button("💾 Salva Nuovo Saldo", type="primary")
            if salva_s_btn:
                nuovo_budget_base = round(float(nuovo_saldo) - netto_storico, 2)
                st.session_state["budget_salvato"] = nuovo_budget_base
                salva_tutto_su_url()
                st.success(f"Saldo aggiornato a {nuovo_saldo:.2f} €!")
                st.rerun()

        st.markdown("---")
        st.header("⚙️ Regole Giocate")
        m_corr = int(st.session_state.get("max_g_salvato", 3))
        max_giocate_sq = st.number_input("🛑 Max giocate per squadra", min_value=1, max_value=20, value=m_corr, step=1, key="sb_maxg_in")
        if max_giocate_sq != m_corr:
            st.session_state["max_g_salvato"] = int(max_giocate_sq)
            salva_tutto_su_url()

        st.markdown("---")
        st.subheader("💾 Backup & Ripristino Dati")
        if st.secrets.get("GITHUB_TOKEN", ""):
            st.success("☁️ Sincronizzato su GitHub")
        else:
            st.warning("⚠️ Token GitHub non trovato")

        spese_export = []
        for r in st.session_state.registro_spese:
            copia = dict(r)
            if isinstance(copia.get("Data"), date):
                copia["Data"] = copia["Data"].isoformat()
            spese_export.append(copia)

        dati_json = json.dumps({
            "budget": float(st.session_state.get("budget_salvato", 100.0)),
            "max_g": max_giocate_sq,
            "api_keys": chiavi,
            "api_key_idx": st.session_state.get("api_key_idx", 0),
            "crediti_per_chiave": mappa_c,
            "squadre": st.session_state.storico_squadre,
            "risultati_manuali": st.session_state.get("risultati_manuali_match", {}),
            "spese": spese_export
        }, ensure_ascii=False, indent=2)

        st.download_button("📥 Scarica Backup (.json)", data=dati_json, file_name=f"backup_calcio_{date.today()}.json", mime="application/json")

        file_up = st.file_uploader("📤 Carica Backup (.json)", type=["json"])
        if file_up is not None:
            if st.button("✅ Ripristina Dati"):
                try:
                    contenuto = json.loads(file_up.read().decode("utf-8"))
                    if "budget" in contenuto: st.session_state["budget_salvato"] = float(contenuto["budget"])
                    if "max_g" in contenuto: st.session_state["max_g_salvato"] = int(contenuto["max_g"])
                    if "api_keys" in contenuto: st.session_state["api_keys_list"] = contenuto["api_keys"]
                    if "crediti_per_chiave" in contenuto: st.session_state["crediti_per_chiave"] = contenuto["crediti_per_chiave"]
                    if "squadre" in contenuto: st.session_state.storico_squadre = contenuto["squadre"]
                    if "risultati_manuali" in contenuto: st.session_state["risultati_manuali_match"] = contenuto["risultati_manuali"]
                    if "spese" in contenuto:
                        spese_imp = []
                        for item in contenuto["spese"]:
                            if "Data" in item:
                                item["Data"] = date.fromisoformat(item["Data"])
                            spese_imp.append(item)
                        st.session_state.registro_spese = spese_imp
                    salva_tutto_su_url()
                    st.success("Dati ripristinati!")
                    st.rerun()
                except Exception as e:
                    st.error(f"File non valido: {e}")

    return float(st.session_state.get("budget_salvato", 100.0)), max_giocate_sq
