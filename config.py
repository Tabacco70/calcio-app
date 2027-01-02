DEFAULT_API_KEY = "306a06e3e43603976221f0ab8f93addd"
GITHUB_REPO = "Tabacco70/calcio-app"
GITHUB_FILE = "dati_salvati.json"

MAX_GIOCATE_DEFAULT = 3
BUDGET_DEFAULT = 100.0
MAX_PARTITE_SISTEMA = 8

PROFILI = {
    "🟢 Prudente": {"q_min": 1.40, "q_max": 1.85, "prob_min": 65.0, "ev_min": 2.0},
    "🟡 Equilibrato": {"q_min": 1.70, "q_max": 2.20, "prob_min": 60.0, "ev_min": 4.0},
    "🔴 Quota Alta": {"q_min": 2.10, "q_max": 3.30, "prob_min": 50.0, "ev_min": 5.0},
}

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
    "Turchia - Super Lig": {"code": "T1", "odds": "soccer_turkey_super_league", "top": False},
}
