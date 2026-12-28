import streamlit as st
import pandas as pd
import numpy as np
import requests
from scipy.stats import poisson, norm
from datetime import datetime

st.set_page_config(page_title="Betano Live-Quoten & Verletzungs-Cockpit", page_icon="🏆", layout="centered")

if "wett_liste" not in st.session_state:
    st.session_state.wett_liste = list()

TOR_LINIEN = (0.5, 1.5, 2.5, 3.5, 4.5, 5.5)

CSV_ZUORDNUNG = {
    "soccer_germany_bundesliga": "D1",
    "soccer_germany_bundesliga2": "D2",
    "soccer_germany_liga3": "D3",
    "soccer_epl": "E0",
    "soccer_efl_champ": "E1",
    "soccer_england_league1": "E2",
    "soccer_england_league2": "E3",
    "soccer_england_national_league": "EC",
    "soccer_spain_la_liga": "SP1",
    "soccer_spain_segunda_division": "SP2",
    "soccer_italy_serie_a": "I1",
    "soccer_italy_serie_b": "I2",
    "soccer_france_ligue_one": "F1",
    "soccer_france_ligue_two": "F2",
    "soccer_portugal_primeira_liga": "P1",
    "soccer_netherlands_eredivisie": "N1",
    "soccer_belgium_first_div": "B1",
    "soccer_turkey_super_league": "T1",
    "soccer_greece_super_league": "G1",
    "soccer_spl": "SC0"
}

@st.cache_data(ttl=3600)
def lade_alle_verfuegbaren_ligen(api_key):
    if not api_key:
        return dict()
    host = "https://api." + "the-odds-api" + ".com"
    url = host + "/v4/sports/"
    try:
        resp = requests.get(url, params={"apiKey": api_key}, timeout=10)
        if resp.status_code != 200:
            return dict()
        daten = resp.json()
        ergebnis = dict()
        for item in daten:
            gruppe = item.get("group", "")
            key = item.get("key", "")
            titel = item.get("title", key)
            if gruppe == "Soccer" or "soccer_" in key:
                ergebnis[f"⚽ {titel}"] = (key, CSV_ZUORDNUNG.get(key, "MANUELL"), "fussball")
            elif gruppe == "Basketball" or "basketball_" in key:
                ergebnis[f"🏀 {titel}"] = (key, "BASKET", "basket")
            elif gruppe == "Tennis" or "tennis_" in key:
                ergebnis[f"🎾 {titel}"] = (key, "TENNIS", "tennis")
        return dict(sorted(ergebnis.items()))
    except Exception:
        return dict()

@st.cache_data(ttl=900)
def lade_live_spiele(sport_key, api_key):
    if not api_key:
        return list()
    host = "https://api." + "the-odds-api" + ".com"
    pfad = f"/v4/sports/{sport_key}/odds/"
    params = {"apiKey": api_key, "regions": "eu", "markets": "h2h,totals", "oddsFormat": "decimal"}
    try:
        resp = requests.get(host + pfad, params=params, timeout=10)
        return resp.json() if resp.status_code == 200 else list()
    except Exception:
        return list()
@st.cache_data(ttl=3600)
def lade_verletzungen_fussball(heim_name, ausw_name, datum_str, sports_key):
    if not sports_key:
        return list(), list(), "Kein API-Sports Key hinterlegt"
    base_url = "https://v3.football." + "api-sports" + ".io"
    headers = {"x-apisports-key": sports_key}
    try:
        r_fix = requests.get(base_url + "/fixtures", headers=headers, params={"date": datum_str}, timeout=10)
        if r_fix.status_code != 200:
            return list(), list(), "API-Abruf limitiert oder ungültig"
        fixtures = r_fix.json().get("response", list())
        fixture_id, home_id, away_id = None, None, None
        h_low, a_low = heim_name.lower(), ausw_name.lower()
        for f in fixtures:
            fh = f.get("teams", dict()).get("home", dict()).get("name", "").lower()
            fa = f.get("teams", dict()).get("away", dict()).get("name", "").lower()
            if (h_low[:5] in fh or fh[:5] in h_low) and (a_low[:5] in fa or fa[:5] in a_low):
                fixture_id = f.get("fixture", dict()).get("id")
                home_id = f.get("teams", dict()).get("home", dict()).get("id")
                away_id = f.get("teams", dict()).get("away", dict()).get("id")
                break
        if not fixture_id:
            return list(), list(), "Spiel in Verletzungs-Datenbank noch nicht gelistet"
        r_inj = requests.get(base_url + "/injuries", headers=headers, params={"fixture": fixture_id}, timeout=10)
        inj_list = r_inj.json().get("response", list()) if r_inj.status_code == 200 else list()
        heim_ausfaelle, ausw_ausfaelle = list(), list()
        for item in inj_list:
            p_name = item.get("player", dict()).get("name", "")
            reason = item.get("player", dict()).get("reason", "Ausfall")
            t_id = item.get("team", dict()).get("id")
            eintrag = f"{p_name} ({reason})"
            if t_id == home_id and eintrag not in heim_ausfaelle:
                heim_ausfaelle.append(eintrag)
            elif t_id == away_id and eintrag not in ausw_ausfaelle:
                ausw_ausfaelle.append(eintrag)
        return heim_ausfaelle, ausw_ausfaelle, "OK"
    except Exception as e:
        return list(), list(), f"Hinweis: {e}"

def zeige_ergebnis(titel, prob, quote, bankroll):
    faire_quote = 100 / prob if prob > 0 else 99.0
    ev = ((prob / 100) * quote - 1) * 100
    p = prob / 100.0
    b = quote - 1.0
    kelly = ((b * p) - (1 - p)) / b if b > 0 else 0
    empf_prozent = min(max(kelly * 0.25 * 100, 0), 5.0)
    if empf_prozent == 0 and prob >= 52.0 and ev >= -15.0:
        empf_prozent = 2.0
    einsatz_euro = (bankroll * empf_prozent) / 100.0

    if (prob >= 52.0 and ev >= -15.0) or (ev >= 3.0 and prob >= 40.0):
        st.success(f"**🟢 GRÜN – EMPFEHLUNG: {titel}**\n\n"
                   f"Wahrscheinlichkeit: **{prob:.1f}%** (Faire Quote: {faire_quote:.2f}) | "
                   f"Quote: **{quote:.2f}** | EV: **{ev:+.1f}%**\n\n"
                   f"💡 *Empfohlener Einsatz:* **{einsatz_euro:.2f} €** ({empf_prozent:.1f}% deines Guthabens)")
    elif (prob >= 42.0 and ev >= -15.0) or (ev > 0):
        st.warning(f"**🟡 GELB – MIT RISIKO: {titel}**\n\n"
                   f"Wahrscheinlichkeit: **{prob:.1f}%** (Faire Quote: {faire_quote:.2f}) | "
                   f"Quote: **{quote:.2f}** | EV: **{ev:+.1f}%**\n\n"
                   f"💡 *Maximaler Einsatz:* **{max(einsatz_euro, bankroll*0.01):.2f} €** (1% Risiko-Einsatz)")
    else:
        st.error(f"**🔴 ROT – NICHT WETTEN: {titel}**\n\n"
                 f"Wahrscheinlichkeit: **{prob:.1f}%** (Faire Quote: {faire_quote:.2f}) | "
                 f"Quote: **{quote:.2f}** | EV: **{ev:+.1f}%**")
@st.cache_data(ttl=1800)
def lade_rohe_tabelle(liga_code):
    domain = "https://www." + "football-data" + ".co.uk"
    pfad = f"/mmz4281/2627/{liga_code}.csv"
    return pd.read_csv(domain + pfad)

@st.cache_data(ttl=3600)
def lade_liga_daten(liga_code):
    df = lade_rohe_tabelle(liga_code)
    hat_schuesse = 'HST' in df.columns and 'AST' in df.columns
    spalten = ['HomeTeam', 'AwayTeam', 'FTHG', 'FTAG'] + (['HST', 'AST'] if hat_schuesse else list())
    df = df[spalten].dropna()
    df['weight'] = 1.0
    df.loc[int(len(df) * 0.75):, 'weight'] = 1.5
    avg_home = np.average(df['FTHG'], weights=df['weight'])
    avg_away = np.average(df['FTAG'], weights=df['weight'])
    if hat_schuesse:
        avg_hst = np.average(df['HST'], weights=df['weight'])
        avg_ast = np.average(df['AST'], weights=df['weight'])
    teams = sorted(df['HomeTeam'].unique())
    stats = dict()
    for t in teams:
        h_df, a_df = df[df['HomeTeam'] == t], df[df['AwayTeam'] == t]
        att_h = (np.average(h_df['FTHG'], weights=h_df['weight']) if len(h_df) > 0 else avg_home) / avg_home
        def_h = (np.average(h_df['FTAG'], weights=h_df['weight']) if len(h_df) > 0 else avg_away) / avg_away
        att_a = (np.average(a_df['FTAG'], weights=a_df['weight']) if len(a_df) > 0 else avg_away) / avg_away
        def_a = (np.average(a_df['FTHG'], weights=a_df['weight']) if len(a_df) > 0 else avg_home) / avg_home
        if hat_schuesse and len(h_df) > 0 and len(a_df) > 0:
            att_h = 0.7 * att_h + 0.3 * (np.average(h_df['HST'], weights=h_df['weight']) / avg_hst)
            def_h = 0.7 * def_h + 0.3 * (np.average(h_df['AST'], weights=h_df['weight']) / avg_ast)
            att_a = 0.7 * att_a + 0.3 * (np.average(a_df['AST'], weights=a_df['weight']) / avg_ast)
            def_a = 0.7 * def_a + 0.3 * (np.average(a_df['HST'], weights=a_df['weight']) / avg_hst)
        stats[t] = {'att_h': att_h, 'def_h': def_h, 'att_a': att_a, 'def_a': def_a}
    return stats, avg_home, avg_away, teams, hat_schuesse

def finde_team_passend(api_name, csv_teams):
    if api_name in csv_teams:
        return api_name
    for t in csv_teams:
        if t.lower() in api_name.lower() or api_name.lower() in t.lower():
            return t
    for w in [w for w in api_name.split() if len(w) > 3]:
        for t in csv_teams:
            if w.lower() in t.lower():
                return t
    return None

def dixon_coles_matrix(exp_h, exp_a, rho=-0.08):
    matrix = np.outer(poisson.pmf(range(10), exp_h), poisson.pmf(range(10), exp_a))
    matrix.itemset((0, 0), matrix.item(0, 0) * max(0, 1 - exp_h * exp_a * rho))
    matrix.itemset((0, 1), matrix.item(0, 1) * max(0, 1 + exp_h * rho))
    matrix.itemset((1, 0), matrix.item(1, 0) * max(0, 1 + exp_a * rho))
    matrix.itemset((1, 1), matrix.item(1, 1) * max(0, 1 - rho))
    matrix /= np.sum(matrix)
    return matrix
st.title("🏆 Live-Quoten & Verletzungs-Cockpit")

c_top1, c_top2, c_top3 = st.columns(3)
with c_top1:
    bankroll = st.number_input("💰 Bankroll (€):", min_value=10.0, value=100.0, step=10.0)
with c_top2:
    def_odds = st.secrets["ODDS_API_KEY"] if "ODDS_API_KEY" in st.secrets else ""
    api_key = st.text_input("🔑 Odds API Key:", value=def_odds, type="password")
with c_top3:
    def_sports = st.secrets["API_SPORTS_KEY"] if "API_SPORTS_KEY" in st.secrets else ""
    sports_key = st.text_input("🏥 API-Sports Key:", value=def_sports, type="password")

tab_live, tab_manuell, tab_tracker = st.tabs([
    "⚡ Live-Spiele & Quoten (Alle API-Ligen)", "✍️ Manuell (Mini-Ligen / Exoten)", f"📋 Meine Wetten ({len(st.session_state.wett_liste)})"
])

with tab_live:
    if not api_key:
        st.info("Trage oben deinen **Odds API Key** ein (oder speichere beide Keys unter Manage App -> Settings -> Secrets).")
    else:
        alle_ligen = lade_alle_verfuegbaren_ligen(api_key)
        if not alle_ligen:
            st.error("Ligen konnten nicht geladen werden. Bitte prüfe deinen Odds API Key.")
        else:
            st.caption(f"✅ {len(alle_ligen)} aktive Ligen & Turniere weltweit geladen (einfach im Feld tippen zum Suchen!):")
            gew_liga = st.selectbox("1. Sportart & Liga wählen (zum Suchen einfach losschreiben):", list(alle_ligen.keys()))
            sport_key, csv_code, typ = alle_ligen[gew_liga]
            spiele_liste = lade_live_spiele(sport_key, api_key)
            
            if not spiele_liste:
                st.warning("Aktuell keine kommenden Spiele mit offenen Quoten in dieser Liga gefunden.")
            else:
                spiel_namen = [f"{s['home_team']} vs. {s['away_team']} ({s['commence_time'][:10]})" for s in spiele_liste]
                ausw_idx = st.selectbox("2. Kommendes Spiel anklicken (Quoten & Verletzungen laden automatisch!):", range(len(spiel_namen)), format_func=lambda i: spiel_namen[i])
                spiel = spiele_liste[ausw_idx]
                
                heim_api = spiel['home_team']
                ausw_api = spiel['away_team']
                spiel_datum = spiel['commence_time'][:10]
                
                auto_impact = 0
                if typ == "fussball" and sports_key:
                    h_inj, a_inj, inj_status = lade_verletzungen_fussball(heim_api, ausw_api, spiel_datum, sports_key)
                    if h_inj or a_inj:
                        auto_impact = min(max((len(a_inj) - len(h_inj)) * 3, -25), 25)
                        st.warning(f"🏥 **Automatischer Verletzungs-Report gefunden!**\n\n"
                                   f"**{heim_api} Ausfälle ({len(h_inj)}):** {', '.join(h_inj) if h_inj else 'Keine'}\n\n"
                                   f"**{ausw_api} Ausfälle ({len(a_inj)}):** {', '.join(a_inj) if a_inj else 'Keine'}")
                    else:
                        st.caption(f"🏥 Verletzungs-Check: {inj_status}")

                q1_list, qx_list, q2_list = list(), list(), list()
                tot_line = 2.5 if typ == "fussball" else 180.5
                q_ov_list, q_un_list = list(), list()
                
                for bm in spiel.get('bookmakers', list()):
                    for m in bm.get('markets', list()):
                        if m['key'] == 'h2h':
                            for out in m['outcomes']:
                                if out['name'] == heim_api:
                                    q1_list.append(out['price'])
                                elif out['name'] == ausw_api:
                                    q2_list.append(out['price'])
                                elif out['name'] == 'Draw':
                                    qx_list.append(out['price'])
                        elif m['key'] == 'totals':
                            for out in m['outcomes']:
                                if 'point' in out:
                                    tot_line = out['point']
                                if out['name'] == 'Over':
                                    q_ov_list.append(out['price'])
                                elif out['name'] == 'Under':
                                    q_un_list.append(out['price'])

                q1_auto = round(float(np.mean(q1_list)), 2) if q1_list else 2.00
                qx_auto = round(float(np.mean(qx_list)), 2) if qx_list else 3.40
                q2_auto = round(float(np.mean(q2_list)), 2) if q2_list else 3.20
                q_ov_auto = round(float(np.mean(q_ov_list)), 2) if q_ov_list else 1.85
                q_un_auto = round(float(np.mean(q_un_list)), 2) if q_un_list else 1.90

                st.caption(f"Quoten aus {len(spiel.get('bookmakers', list()))} Buchmachern geladen (bei Bedarf an Betano anpassen):")
                
                if typ == "fussball":
                    qc1, qc2, qc3 = st.columns(3)
                    q1_live = qc1.number_input("Quote 1 (Heim)", 1.01, 50.0, q1_auto, 0.05, key=f"q1_{spiel['id']}")
                    qx_live = qc2.number_input("Quote X (Unent.)", 1.01, 50.0, qx_auto, 0.05, key=f"qx_{spiel['id']}")
                    q2_live = qc3.number_input("Quote 2 (Ausw.)", 1.01, 50.0, q2_auto, 0.05, key=f"q2_{spiel['id']}")
                    
                    tc1, tc2, tc3 = st.columns(3)
                    linie_live = tc1.selectbox("Über/Unter Linie:", TOR_LINIEN, index=2, key=f"lin_{spiel['id']}")
                    q_ov_live = tc2.number_input(f"Quote Über {linie_live}", 1.01, 50.0, q_ov_auto, 0.05, key=f"qov_{spiel['id']}")
                    q_un_live = tc3.number_input(f"Quote Unter {linie_live}", 1.01, 50.0, q_un_auto, 0.05, key=f"qun_{spiel['id']}")
                else:
                    qc1, qc2 = st.columns(2)
                    q1_live = qc1.number_input(f"Quote Sieg {heim_api}", 1.01, 50.0, q1_auto, 0.05, key=f"q1_{spiel['id']}")
                    q2_live = qc2.number_input(f"Quote Sieg {ausw_api}", 1.01, 50.0, q2_auto, 0.05, key=f"q2_{spiel['id']}")
                    if typ == "basket":
                        tc1, tc2, tc3 = st.columns(3)
                        linie_live = tc1.number_input("Punkte-Linie:", 100.0, 280.0, float(tot_line), 0.5, key=f"blin_{spiel['id']}")
                        q_ov_live = tc2.number_input("Quote Über Punkte", 1.01, 20.0, q_ov_auto, 0.05, key=f"bqov_{spiel['id']}")
                        q_un_live = tc3.number_input("Quote Unter Punkte", 1.01, 20.0, q_un_auto, 0.05, key=f"bqun_{spiel['id']}")

                impact_live = st.slider("Verletzungs- & News-Einfluss (% automatisch vorausgefüllt):", -25, 25, auto_impact, 1, key=f"imp_{spiel['id']}")

                if st.button("🚀 Live-Spiel komplett analysieren", type="primary", use_container_width=True):
                    if typ == "fussball":
                        raw1, rawx, raw2 = 1/q1_auto, 1/qx_auto, 1/q2_auto
                        overround = raw1 + rawx + raw2
                        mkt_p1, mkt_px, mkt_p2 = (raw1/overround)*100, (rawx/overround)*100, (raw2/overround)*100
                        
                        hat_csv = False
                        if csv_code != "MANUELL":
                            try:
                                stats, avg_h, avg_a, csv_teams, _ = lade_liga_daten(csv_code)
                                h_match = finde_team_passend(heim_api, csv_teams)
                                a_match = finde_team_passend(ausw_api, csv_teams)
                                if h_match and a_match:
                                    exp_h = stats[h_match]['att_h'] * stats[a_match]['def_a'] * avg_h
                                    exp_a = stats[a_match]['att_a'] * stats[h_match]['def_h'] * avg_a
                                    hat_csv = True
                            except Exception:
                                pass
                        
                        if not hat_csv:
                            tot_goals = 2.65 if q_ov_auto >= q_un_auto else 2.95
                            ratio = mkt_p1 / max(mkt_p1 + mkt_p2, 1.0)
                            exp_h = max(tot_goals * ratio, 0.3)
                            exp_a = max(tot_goals * (1 - ratio), 0.3)
                            
                        faktor = impact_live / 100.0
                        if faktor < 0:
                            exp_h *= (1 + faktor)
                        elif faktor > 0:
                            exp_a *= (1 - faktor)
                            
                        prob_matrix = dixon_coles_matrix(exp_h, exp_a)
                        stat_p1 = np.sum(np.tril(prob_matrix, -1)) * 100
                        stat_px = np.sum(np.diag(prob_matrix)) * 100
                        stat_p2 = np.sum(np.triu(prob_matrix, 1)) * 100
                        
                        p1 = 0.5 * stat_p1 + 0.5 * mkt_p1 if hat_csv else stat_p1
                        px = 0.5 * stat_px + 0.5 * mkt_px if hat_csv else stat_px
                        p2 = 0.5 * stat_p2 + 0.5 * mkt_p2 if hat_csv else stat_p2
                        
                        alle_linien = dict()
                        for l in TOR_LINIEN:
                            p_u = sum(prob_matrix.item(i, j) * 100 for i in range(10) for j in range(10) if i + j <= int(l))
                            alle_linien[l] = {"ov": 100 - p_u, "un": p_u}
                            
                        st.session_state.letztes_spiel = {
                            "liga_code": csv_code, "heim": heim_api, "ausw": ausw_api,
                            "p1": p1, "px": px, "p2": p2, "p_btts": np.sum(prob_matrix[1:, 1:]) * 100,
                            "exp_h": exp_h, "exp_a": exp_a, "alle_linien": alle_linien,
                            "tor_linie": linie_live, "q1": q1_live, "qx": qx_live, "q2": q2_live,
                            "q_over": q_ov_live, "q_under": q_un_live
                        }
st.title("🏆 Live-Quoten & Verletzungs-Cockpit")

c_top1, c_top2, c_top3 = st.columns(3)
with c_top1:
    bankroll = st.number_input("💰 Bankroll (€):", min_value=10.0, value=100.0, step=10.0)
with c_top2:
    def_odds = st.secrets["ODDS_API_KEY"] if "ODDS_API_KEY" in st.secrets else ""
    api_key = st.text_input("🔑 Odds API Key:", value=def_odds, type="password")
with c_top3:
    def_sports = st.secrets["API_SPORTS_KEY"] if "API_SPORTS_KEY" in st.secrets else ""
    sports_key = st.text_input("🏥 API-Sports Key:", value=def_sports, type="password")

tab_live, tab_manuell, tab_tracker = st.tabs([
    "⚡ Live-Spiele & Quoten (Alle API-Ligen)", "✍️ Manuell (Mini-Ligen / Exoten)", f"📋 Meine Wetten ({len(st.session_state.wett_liste)})"
])

with tab_live:
    if not api_key:
        st.info("Trage oben deinen **Odds API Key** ein (oder speichere beide Keys unter Manage App -> Settings -> Secrets).")
    else:
        alle_ligen = lade_alle_verfuegbaren_ligen(api_key)
        if not alle_ligen:
            st.error("Ligen konnten nicht geladen werden. Bitte prüfe deinen Odds API Key.")
        else:
            st.caption(f"✅ {len(alle_ligen)} aktive Ligen & Turniere weltweit geladen (einfach im Feld tippen zum Suchen!):")
            gew_liga = st.selectbox("1. Sportart & Liga wählen (zum Suchen einfach losschreiben):", list(alle_ligen.keys()))
            sport_key, csv_code, typ = alle_ligen[gew_liga]
            spiele_liste = lade_live_spiele(sport_key, api_key)
            
            if not spiele_liste:
                st.warning("Aktuell keine kommenden Spiele mit offenen Quoten in dieser Liga gefunden.")
            else:
                spiel_namen = [f"{s['home_team']} vs. {s['away_team']} ({s['commence_time'][:10]})" for s in spiele_liste]
                ausw_idx = st.selectbox("2. Kommendes Spiel anklicken (Quoten & Verletzungen laden automatisch!):", range(len(spiel_namen)), format_func=lambda i: spiel_namen[i])
                spiel = spiele_liste[ausw_idx]
                
                heim_api = spiel['home_team']
                ausw_api = spiel['away_team']
                spiel_datum = spiel['commence_time'][:10]
                
                auto_impact = 0
                if typ == "fussball" and sports_key:
                    h_inj, a_inj, inj_status = lade_verletzungen_fussball(heim_api, ausw_api, spiel_datum, sports_key)
                    if h_inj or a_inj:
                        auto_impact = min(max((len(a_inj) - len(h_inj)) * 3, -25), 25)
                        st.warning(f"🏥 **Automatischer Verletzungs-Report gefunden!**\n\n"
                                   f"**{heim_api} Ausfälle ({len(h_inj)}):** {', '.join(h_inj) if h_inj else 'Keine'}\n\n"
                                   f"**{ausw_api} Ausfälle ({len(a_inj)}):** {', '.join(a_inj) if a_inj else 'Keine'}")
                    else:
                        st.caption(f"🏥 Verletzungs-Check: {inj_status}")

                q1_list, qx_list, q2_list = list(), list(), list()
                tot_line = 2.5 if typ == "fussball" else 180.5
                q_ov_list, q_un_list = list(), list()
                
                for bm in spiel.get('bookmakers', list()):
                    for m in bm.get('markets', list()):
                        if m['key'] == 'h2h':
                            for out in m['outcomes']:
                                if out['name'] == heim_api:
                                    q1_list.append(out['price'])
                                elif out['name'] == ausw_api:
                                    q2_list.append(out['price'])
                                elif out['name'] == 'Draw':
                                    qx_list.append(out['price'])
                        elif m['key'] == 'totals':
                            for out in m['outcomes']:
                                if 'point' in out:
                                    tot_line = out['point']
                                if out['name'] == 'Over':
                                    q_ov_list.append(out['price'])
                                elif out['name'] == 'Under':
                                    q_un_list.append(out['price'])

                q1_auto = round(float(np.mean(q1_list)), 2) if q1_list else 2.00
                qx_auto = round(float(np.mean(qx_list)), 2) if qx_list else 3.40
                q2_auto = round(float(np.mean(q2_list)), 2) if q2_list else 3.20
                q_ov_auto = round(float(np.mean(q_ov_list)), 2) if q_ov_list else 1.85
                q_un_auto = round(float(np.mean(q_un_list)), 2) if q_un_list else 1.90

                st.caption(f"Quoten aus {len(spiel.get('bookmakers', list()))} Buchmachern geladen (bei Bedarf an Betano anpassen):")
                
                if typ == "fussball":
                    qc1, qc2, qc3 = st.columns(3)
                    q1_live = qc1.number_input("Quote 1 (Heim)", 1.01, 50.0, q1_auto, 0.05, key=f"q1_{spiel['id']}")
                    qx_live = qc2.number_input("Quote X (Unent.)", 1.01, 50.0, qx_auto, 0.05, key=f"qx_{spiel['id']}")
                    q2_live = qc3.number_input("Quote 2 (Ausw.)", 1.01, 50.0, q2_auto, 0.05, key=f"q2_{spiel['id']}")
                    
                    tc1, tc2, tc3 = st.columns(3)
                    linie_live = tc1.selectbox("Über/Unter Linie:", TOR_LINIEN, index=2, key=f"lin_{spiel['id']}")
                    q_ov_live = tc2.number_input(f"Quote Über {linie_live}", 1.01, 50.0, q_ov_auto, 0.05, key=f"qov_{spiel['id']}")
                    q_un_live = tc3.number_input(f"Quote Unter {linie_live}", 1.01, 50.0, q_un_auto, 0.05, key=f"qun_{spiel['id']}")
                else:
                    qc1, qc2 = st.columns(2)
                    q1_live = qc1.number_input(f"Quote Sieg {heim_api}", 1.01, 50.0, q1_auto, 0.05, key=f"q1_{spiel['id']}")
                    q2_live = qc2.number_input(f"Quote Sieg {ausw_api}", 1.01, 50.0, q2_auto, 0.05, key=f"q2_{spiel['id']}")
                    if typ == "basket":
                        tc1, tc2, tc3 = st.columns(3)
                        linie_live = tc1.number_input("Punkte-Linie:", 100.0, 280.0, float(tot_line), 0.5, key=f"blin_{spiel['id']}")
                        q_ov_live = tc2.number_input("Quote Über Punkte", 1.01, 20.0, q_ov_auto, 0.05, key=f"bqov_{spiel['id']}")
                        q_un_live = tc3.number_input("Quote Unter Punkte", 1.01, 20.0, q_un_auto, 0.05, key=f"bqun_{spiel['id']}")

                impact_live = st.slider("Verletzungs- & News-Einfluss (% automatisch vorausgefüllt):", -25, 25, auto_impact, 1, key=f"imp_{spiel['id']}")

                if st.button("🚀 Live-Spiel komplett analysieren", type="primary", use_container_width=True):
                    if typ == "fussball":
                        raw1, rawx, raw2 = 1/q1_auto, 1/qx_auto, 1/q2_auto
                        overround = raw1 + rawx + raw2
                        mkt_p1, mkt_px, mkt_p2 = (raw1/overround)*100, (rawx/overround)*100, (raw2/overround)*100
                        
                        hat_csv = False
                        if csv_code != "MANUELL":
                            try:
                                stats, avg_h, avg_a, csv_teams, _ = lade_liga_daten(csv_code)
                                h_match = finde_team_passend(heim_api, csv_teams)
                                a_match = finde_team_passend(ausw_api, csv_teams)
                                if h_match and a_match:
                                    exp_h = stats[h_match]['att_h'] * stats[a_match]['def_a'] * avg_h
                                    exp_a = stats[a_match]['att_a'] * stats[h_match]['def_h'] * avg_a
                                    hat_csv = True
                            except Exception:
                                pass
                        
                        if not hat_csv:
                            tot_goals = 2.65 if q_ov_auto >= q_un_auto else 2.95
                            ratio = mkt_p1 / max(mkt_p1 + mkt_p2, 1.0)
                            exp_h = max(tot_goals * ratio, 0.3)
                            exp_a = max(tot_goals * (1 - ratio), 0.3)
                            
                        faktor = impact_live / 100.0
                        if faktor < 0:
                            exp_h *= (1 + faktor)
                        elif faktor > 0:
                            exp_a *= (1 - faktor)
                            
                        prob_matrix = dixon_coles_matrix(exp_h, exp_a)
                        stat_p1 = np.sum(np.tril(prob_matrix, -1)) * 100
                        stat_px = np.sum(np.diag(prob_matrix)) * 100
                        stat_p2 = np.sum(np.triu(prob_matrix, 1)) * 100
                        
                        p1 = 0.5 * stat_p1 + 0.5 * mkt_p1 if hat_csv else stat_p1
                        px = 0.5 * stat_px + 0.5 * mkt_px if hat_csv else stat_px
                        p2 = 0.5 * stat_p2 + 0.5 * mkt_p2 if hat_csv else stat_p2
                        
                        alle_linien = dict()
                        for l in TOR_LINIEN:
                            p_u = sum(prob_matrix.item(i, j) * 100 for i in range(10) for j in range(10) if i + j <= int(l))
                            alle_linien[l] = {"ov": 100 - p_u, "un": p_u}
                            
                        st.session_state.letztes_spiel = {
                            "liga_code": csv_code, "heim": heim_api, "ausw": ausw_api,
                            "p1": p1, "px": px, "p2": p2, "p_btts": np.sum(prob_matrix[1:, 1:]) * 100,
                            "exp_h": exp_h, "exp_a": exp_a, "alle_linien": alle_linien,
                            "tor_linie": linie_live, "q1": q1_live, "qx": qx_live, "q2": q2_live,
                            "q_over": q_ov_live, "q_under": q_un_live
                        }
                    else:
                        raw1, raw2 = 1/q1_auto, 1/q2_auto
                        overround = raw1 + raw2
                        p1_fair = min(max(((raw1 / overround) * 100) + impact_live, 2.0), 98.0)
                        p2_fair = 100.0 - p1_fair

                        st.divider()
                        st.subheader(f"📊 Live-Analyse: {heim_api} vs. {ausw_api}")
                        zeige_ergebnis(f"Sieg {heim_api}", p1_fair, q1_live, bankroll)
                        zeige_ergebnis(f"Sieg {ausw_api}", p2_fair, q2_live, bankroll)

                        if typ == "basket" and q_ov_list and q_un_list:
                            ro, ru = 1/q_ov_auto, 1/q_un_auto
                            po_fair = (ro / (ro + ru)) * 100
                            zeige_ergebnis(f"Über {linie_live} Punkte", po_fair, q_ov_live, bankroll)
                            zeige_ergebnis(f"Unter {linie_live} Punkte", 100 - po_fair, q_un_live, bankroll)
    if "letztes_spiel" in st.session_state:
        ls = st.session_state.letztes_spiel
        st.divider()
        st.subheader(f"📊 Ergebnis: {ls['heim']} vs. {ls['ausw']}")
        
        m1, m2 = st.columns(2)
        m1.metric("Erwartete Tore", f"{ls['exp_h']:.2f} : {ls['exp_a']:.2f}")
        m2.metric("Beide treffen (Ja)", f"{ls['p_btts']:.1f}%")

        lin_dict = ls['alle_linien']
        alle_wetten = [
            {"name": f"Heimsieg ({ls['heim']})", "prob": ls['p1']},
            {"name": "Unentschieden (X)", "prob": ls['px']},
            {"name": f"Auswärtssieg ({ls['ausw']})", "prob": ls['p2']},
            {"name": f"Doppelte Chance 1X ({ls['heim']} oder X)", "prob": ls['p1'] + ls['px']},
            {"name": f"Doppelte Chance X2 (X oder {ls['ausw']})", "prob": ls['px'] + ls['p2']},
            {"name": "Über 0,5 Tore", "prob": lin_dict.get(0.5).get("ov")},
            {"name": "Über 1,5 Tore", "prob": lin_dict.get(1.5).get("ov")},
            {"name": "Über 2,5 Tore", "prob": lin_dict.get(2.5).get("ov")},
            {"name": "Unter 2,5 Tore", "prob": lin_dict.get(2.5).get("un")},
            {"name": "Unter 3,5 Tore", "prob": lin_dict.get(3.5).get("un")},
            {"name": "Unter 4,5 Tore", "prob": lin_dict.get(4.5).get("un")},
        ]
        alle_wetten.sort(key=lambda x: x.get("prob"), reverse=True)
        
        st.markdown("### 🥇 Top-3 wahrscheinlichste Ereignisse in diesem Spiel")
        for rang, item in enumerate(alle_wetten[:3], 1):
            w_name = item.get("name")
            w_prob = item.get("prob")
            st.info(f"**Platz {rang}: {w_name}** — Wahrscheinlichkeit: **{w_prob:.1f}%** (Faire Quote: {100/w_prob:.2f})")

        st.markdown("### 2. Alle Über / Unter Tor-Linien im Überblick")
        def tor_ampel(prob, quote=None):
            if quote is not None:
                ev = ((prob / 100) * quote - 1) * 100
                if (prob >= 52.0 and ev >= -15.0) or (ev >= 3.0 and prob >= 40.0):
                    return f"🟢 Empfehlung (EV {ev:+.1f}%)"
                elif (prob >= 42.0 and ev >= -15.0) or (ev > 0):
                    return f"🟡 Risiko (EV {ev:+.1f}%)"
                else:
                    return f"🔴 Nicht wetten (EV {ev:+.1f}%)"
            else:
                if prob >= 65.0:
                    return "🟢 Sehr wahrscheinlich"
                elif prob >= 50.0:
                    return "🟡 Möglich / Risiko"
                else:
                    return "🔴 Unwahrscheinlich"

        tabellen_daten = list()
        for l, vals in lin_dict.items():
            p_ov = vals.get("ov")
            p_un = vals.get("un")
            is_selected = (l == ls['tor_linie'])
            tabellen_daten.append({
                "Linie": f"👉 {l} Tore" if is_selected else f"{l} Tore",
                "Über %": f"{p_ov:.1f}%",
                "Faire Quote Über": f"{100/max(p_ov,0.1):.2f}",
                "Ampel Über": tor_ampel(p_ov, ls['q_over'] if is_selected else None),
                "Unter %": f"{p_un:.1f}%",
                "Faire Quote Unter": f"{100/max(p_un,0.1):.2f}",
                "Ampel Unter": tor_ampel(p_un, ls['q_under'] if is_selected else None)
            })
        st.dataframe(pd.DataFrame(tabellen_daten), hide_index=True, use_container_width=True)

        st.markdown("### 3. Spielausgang (1X2) im Ampel-Check")
        zeige_ergebnis(f"Heimsieg ({ls['heim']})", ls['p1'], ls['q1'], bankroll)
        zeige_ergebnis("Unentschieden (X)", ls['px'], ls['qx'], bankroll)
        zeige_ergebnis(f"Auswärtssieg ({ls['ausw']})", ls['p2'], ls['q2'], bankroll)

        st.markdown("### 4. Wette in deine Liste übernehmen")
        tipp_optionen = [
            f"1 ({ls['heim']})", "X (Unentschieden)", f"2 ({ls['ausw']})",
            "1X", "X2", f"Über {ls['tor_linie']}", f"Unter {ls['tor_linie']}"
        ]
        tr1, tr2 = st.columns((2, 1))
        with tr1:
            auswahl_tipp = st.selectbox("Worauf hast du gewettet?", tipp_optionen)
        auto_quote_map = {
            f"1 ({ls['heim']})": ls['q1'],
            "X (Unentschieden)": ls['qx'],
            f"2 ({ls['ausw']})": ls['q2'],
            "1X": round(100 / max(ls['p1'] + ls['px'], 1.0), 2),
            "X2": round(100 / max(ls['px'] + ls['p2'], 1.0), 2),
            f"Über {ls['tor_linie']}": ls['q_over'],
            f"Unter {ls['tor_linie']}": ls['q_under']
        }
        standard_q = float(auto_quote_map.get(auswahl_tipp, 1.70))
        with tr2:
            gespielte_quote = st.number_input("Deine Quote:", 1.01, 50.0, value=standard_q, step=0.05, key=f"tr_q_{auswahl_tipp}_{standard_q}")
        if st.button("➕ Zu 'Meine Wetten' hinzufügen"):
            st.session_state.wett_liste.append({
                "Datum": datetime.now().strftime("%d.%m.%Y"),
                "LigaCode": ls['liga_code'],
                "Spiel": f"{ls['heim']} vs {ls['ausw']}",
                "Heim": ls['heim'], "Ausw": ls['ausw'],
                "Tipp": auswahl_tipp, "Quote": gespielte_quote,
                "Ergebnis": "Offen", "Status": "⏳ Offen"
            })
            st.success("Gespeichert! Oben im Tab '📋 Meine Wetten' kannst du sie verfolgen.")

with tab_manuell:
    st.info("Für alle kleinen Mini-Ligen (z. B. Libyen, Mali, Nigeria, Senegal Ligue 2, ITF-Tennis), die nicht in der Live-API stehen.")
    mc1, mc2 = st.columns(2)
    with mc1:
        m_heim = st.text_input("Heimteam:", value="Heimteam")
        h_sp = st.number_input("Spiele (Heim):", 1, 60, 18, 1)
        h_tf = st.number_input("Tore geschossen (Heim):", 0, 200, 21, 1)
        h_tg = st.number_input("Tore kassiert (Heim):", 0, 200, 21, 1)
        m_q1 = st.number_input("Quote 1:", 1.01, 50.0, 1.70, 0.05)
    with mc2:
        m_ausw = st.text_input("Auswärtsteam:", value="Auswärtsteam")
        a_sp = st.number_input("Spiele (Auswärts):", 1, 60, 18, 1)
        a_tf = st.number_input("Tore geschossen (Auswärts):", 0, 200, 21, 1)
        a_tg = st.number_input("Tore kassiert (Auswärts):", 0, 200, 21, 1)
        m_q2 = st.number_input("Quote 2:", 1.01, 50.0, 4.40, 0.05)
    m_qx = st.number_input("Quote X:", 1.01, 50.0, 3.40, 0.05)
    m_lin = st.selectbox("Tor-Linie:", TOR_LINIEN, index=2, key="m_lin")
    m_qov = st.number_input(f"Quote Über {m_lin}:", 1.01, 50.0, 1.85, 0.05)
    m_qun = st.number_input(f"Quote Unter {m_lin}:", 1.01, 50.0, 1.95, 0.05)
    if st.button("🚀 Manuelles Spiel berechnen", type="primary", use_container_width=True):
        exp_h = max((((h_tf / h_sp) + (a_tg / a_sp)) / 2.0) * 1.10, 0.15)
        exp_a = max((((a_tf / a_sp) + (h_tg / h_sp)) / 2.0) * 0.90, 0.15)
        prob_matrix = dixon_coles_matrix(exp_h, exp_a)
        alle_l = dict()
        for l in TOR_LINIEN:
            p_u = sum(prob_matrix.item(i, j) * 100 for i in range(10) for j in range(10) if i + j <= int(l))
            alle_l[l] = {"ov": 100 - p_u, "un": p_u}
        st.session_state.letztes_spiel = {
            "liga_code": "MANUELL", "heim": m_heim, "ausw": m_ausw,
            "p1": np.sum(np.tril(prob_matrix, -1))*100, "px": np.sum(np.diag(prob_matrix))*100, "p2": np.sum(np.triu(prob_matrix, 1))*100,
            "p_btts": np.sum(prob_matrix[1:, 1:])*100, "exp_h": exp_h, "exp_a": exp_a,
            "alle_linien": alle_l, "tor_linie": m_lin, "q1": m_q1, "qx": m_qx, "q2": m_q2, "q_over": m_qov, "q_under": m_qun
        }
        st.success("Berechnet! Schau im ersten Tab oder hier direkt nach dem Ergebnis.")

with tab_tracker:
    st.subheader("📊 Dein Wett-Dashboard & Trefferquote")
    if len(st.session_state.wett_liste) == 0:
        st.info("Noch keine Wetten gespeichert.")
    else:
        alle_daten = ["Alle Daten"] + sorted(list(set(w["Datum"] for w in st.session_state.wett_liste)), reverse=True)
        gew_datum = st.selectbox("📅 Nach Datum filtern:", alle_daten)
        gefiltert = [w for w in st.session_state.wett_liste if gew_datum == "Alle Daten" or w["Datum"] == gew_datum]
        abgeschlossen = [w for w in gefiltert if w["Status"] in ["✅ Gewonnen", "❌ Verloren"]]
        if abgeschlossen:
            siege = sum(1 for w in abgeschlossen if w["Status"] == "✅ Gewonnen")
            quote_proz = (siege / len(abgeschlossen)) * 100
            d1, d2 = st.columns(2)
            d1.metric("Trefferquote", f"{quote_proz:.1f}%")
            d2.metric("Richtige Wetten", f"{siege} von {len(abgeschlossen)}")
            st.progress(quote_proz / 100.0)

        df_show = pd.DataFrame(gefiltert)[["Datum", "Spiel", "Tipp", "Quote", "Ergebnis", "Status"]]
        def farbe_zeile(row):
            if row["Status"] == "✅ Gewonnen":
                return ["background-color: #d4edda; color: #155724"] * len(row)
            elif row["Status"] == "❌ Verloren":
                return ["background-color: #f8d7da; color: #721c24"] * len(row)
            return [""] * len(row)
        st.dataframe(df_show.style.apply(farbe_zeile, axis=1), hide_index=True, use_container_width=True)

        with st.expander("✏️ Status bearbeiten oder Zeilen löschen", expanded=True):
            df_all = pd.DataFrame(st.session_state.wett_liste)
            edited_df = st.data_editor(
                df_all[["Datum", "Spiel", "Tipp", "Quote", "Ergebnis", "Status"]],
                column_config={"Status": st.column_config.SelectboxColumn("Status", options=["⏳ Offen", "✅ Gewonnen", "❌ Verloren"])},
                num_rows="dynamic", hide_index=True, use_container_width=True
            )
            if len(edited_df) != len(st.session_state.wett_liste):
                st.session_state.wett_liste = edited_df.to_dict('records')
                st.rerun()
            else:
                for idx, row in edited_df.iterrows():
                    st.session_state.wett_liste[idx].update(row.to_dict())
