import streamlit as st
import pandas as pd
import numpy as np
from scipy.stats import poisson, norm
from datetime import datetime

st.set_page_config(page_title="Betano Multi-Sport Profi-Cockpit", page_icon="🏆", layout="centered")

if "wett_liste" not in st.session_state:
    st.session_state.wett_liste = []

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
                   f"Betano: **{quote:.2f}** | EV: **{ev:+.1f}%**\n\n"
                   f"💡 *Empfohlener Einsatz:* **{einsatz_euro:.2f} €** ({empf_prozent:.1f}% deines Guthabens)")
    elif (prob >= 42.0 and ev >= -15.0) or (ev > 0):
        st.warning(f"**🟡 GELB – MIT RISIKO: {titel}**\n\n"
                   f"Wahrscheinlichkeit: **{prob:.1f}%** (Faire Quote: {faire_quote:.2f}) | "
                   f"Betano: **{quote:.2f}** | EV: **{ev:+.1f}%**\n\n"
                   f"💡 *Maximaler Einsatz:* **{max(einsatz_euro, bankroll*0.01):.2f} €** (1% Risiko-Einsatz)")
    else:
        st.error(f"**🔴 ROT – NICHT WETTEN: {titel}**\n\n"
                 f"Wahrscheinlichkeit: **{prob:.1f}%** (Faire Quote: {faire_quote:.2f}) | "
                 f"Betano: **{quote:.2f}** | EV: **{ev:+.1f}%**")

LIGEN = {
    "🌍 Andere Liga (Weltweit / Libyen / Nigeria / Pokal - Manuell)": "MANUELL",
    "Deutschland - 1. Bundesliga": "D1",
    "Deutschland - 2. Bundesliga": "D2",
    "England - Premier League": "E0",
    "England - Championship": "E1",
    "England - League One": "E2",
    "England - League Two": "E3",
    "England - National League (5. Liga)": "EC",
    "Spanien - La Liga": "SP1",
    "Spanien - La Liga 2": "SP2",
    "Italien - Serie A": "I1",
    "Italien - Serie B": "I2",
    "Frankreich - Ligue 1": "F1",
    "Frankreich - Ligue 2": "F2",
    "Portugal - Primeira Liga (Liga Portugal)": "P1",
    "Niederlande - Eredivisie": "N1",
    "Belgien - Jupiler Pro League": "B1",
    "Türkei - Süper Lig": "T1",
    "Griechenland - Super League": "G1",
    "Schottland - Premiership": "SC0"
}

@st.cache_data(ttl=1800)
def lade_rohe_tabelle(liga_code):
    domain = "https://football-data.co.uk"
    pfad = f"/mmz4281/2627/{liga_code}.csv"
    return pd.read_csv(domain + pfad)

@st.cache_data(ttl=3600)
def lade_liga_daten(liga_code):
    df = lade_rohe_tabelle(liga_code)
    hat_schuesse = 'HST' in df.columns and 'AST' in df.columns
    spalten = ['HomeTeam', 'AwayTeam', 'FTHG', 'FTAG'] + (['HST', 'AST'] if hat_schuesse else [])
    df = df[spalten].dropna()
    
    df['weight'] = 1.0
    letzte_spiele = int(len(df) * 0.75)
    df.loc[letzte_spiele:, 'weight'] = 1.5
    
    avg_home = np.average(df['FTHG'], weights=df['weight'])
    avg_away = np.average(df['FTAG'], weights=df['weight'])
    
    if hat_schuesse:
        avg_hst = np.average(df['HST'], weights=df['weight'])
        avg_ast = np.average(df['AST'], weights=df['weight'])
    
    teams = sorted(df['HomeTeam'].unique())
    stats = {}
    
    for t in teams:
        h_df = df[df['HomeTeam'] == t]
        a_df = df[df['AwayTeam'] == t]
        
        h_scored = np.average(h_df['FTHG'], weights=h_df['weight']) if len(h_df) > 0 else avg_home
        h_conceded = np.average(h_df['FTAG'], weights=h_df['weight']) if len(h_df) > 0 else avg_away
        a_scored = np.average(a_df['FTAG'], weights=a_df['weight']) if len(a_df) > 0 else avg_away
        a_conceded = np.average(a_df['FTHG'], weights=a_df['weight']) if len(a_df) > 0 else avg_home
        
        att_h = h_scored / avg_home
        def_h = h_conceded / avg_away
        att_a = a_scored / avg_away
        def_a = a_conceded / avg_home
        
        if hat_schuesse and len(h_df) > 0 and len(a_df) > 0:
            hst_att = np.average(h_df['HST'], weights=h_df['weight']) / avg_hst
            hst_def = np.average(h_df['AST'], weights=h_df['weight']) / avg_ast
            ast_att = np.average(a_df['AST'], weights=a_df['weight']) / avg_ast
            ast_def = np.average(a_df['HST'], weights=a_df['weight']) / avg_hst
            
            att_h = 0.7 * att_h + 0.3 * hst_att
            def_h = 0.7 * def_h + 0.3 * hst_def
            att_a = 0.7 * att_a + 0.3 * ast_att
            def_a = 0.7 * def_a + 0.3 * ast_def
            
        stats[t] = {'att_h': att_h, 'def_h': def_h, 'att_a': att_a, 'def_a': def_a}
        
    return stats, avg_home, avg_away, teams, hat_schuesse

def dixon_coles_matrix(exp_h, exp_a, rho=-0.08):
    matrix = np.outer(poisson.pmf(range(10), exp_h), poisson.pmf(range(10), exp_a))
    matrix[0, 0] *= max(0, 1 - exp_h * exp_a * rho)
    matrix[0, 1] *= max(0, 1 + exp_h * rho)
    matrix[1, 0] *= max(0, 1 + exp_a * rho)
    matrix[1, 1] *= max(0, 1 - rho)
    matrix /= np.sum(matrix)
    return matrix

st.title("🏆 Multi-Sport Wettanalyse-Cockpit")
bankroll = st.number_input("💰 Dein Wett-Guthaben / Bankroll (€):", min_value=10.0, value=100.0, step=10.0)

tab_fussball, tab_tennis, tab_basket, tab_tracker = st.tabs([
    "⚽ Fußball", "🎾 Tennis", "🏀 Basketball", f"📋 Meine Wetten ({len(st.session_state.wett_liste)})"
])

with tab_fussball:
    liga_name = st.selectbox("1. Liga auswählen:", list(LIGEN.keys()))
    liga_code = LIGEN[liga_name]

    if liga_code == "MANUELL":
        st.info("Tippe einfach die **3 Zahlen aus der Betano-Tabelle** ein (Spiele, Tore geschossen, Tore kassiert) – das Tool rechnet den Schnitt selbst!")
        mc1, mc2 = st.columns(2)
        with mc1:
            heimteam = st.text_input("Heimteam (links/oben):", value="Doma United FC")
            h_spiele = st.number_input("Spiele (Heim):", 1, 60, 18, 1)
            h_tore_f = st.number_input("Tore geschossen (Heim):", 0, 200, 21, 1)
            h_tore_g = st.number_input("Tore kassiert (Heim):", 0, 200, 21, 1)
        with mc2:
            auswaertsteam = st.text_input("Auswärtsteam (rechts/unten):", value="Shooting Stars")
            a_spiele = st.number_input("Spiele (Auswärts):", 1, 60, 18, 1)
            a_tore_f = st.number_input("Tore geschossen (Auswärts):", 0, 200, 21, 1)
            a_tore_g = st.number_input("Tore kassiert (Auswärts):", 0, 200, 21, 1)
        hat_schuesse = False
    else:
        stats, avg_h, avg_a, teams, hat_schuesse = lade_liga_daten(liga_code)
        col1, col2 = st.columns(2)
        with col1:
            heimteam = st.selectbox("Heimteam (links/oben):", teams, index=0)
        with col2:
            auswaertsteam = st.selectbox("Auswärtsteam (rechts/unten):", teams, index=1 if len(teams) > 1 else 0)

    st.subheader("2. Betano-Quoten eingeben")
    q_col1, q_col2, q_col3 = st.columns(3)
    with q_col1:
        q1 = st.number_input("Quote 1 (Heim)", 1.01, 50.0, 1.70, 0.05)
    with q_col2:
        qx = st.number_input("Quote X (Unent.)", 1.01, 50.0, 3.40, 0.05)
    with q_col3:
        q2 = st.number_input("Quote 2 (Auswärts)", 1.01, 50.0, 4.40, 0.05)

    t_col1, t_col2, t_col3 = st.columns(3)
    with t_col1:
        tor_linie = st.selectbox("Über/Unter Linie:", [0.5, 1.5, 2.5, 3.5, 4.5, 5.5], index=2)
    with t_col2:
        q_over = st.number_input(f"Quote Über {tor_linie}", 1.01, 50.0, 1.85, 0.05)
    with t_col3:
        q_under = st.number_input(f"Quote Unter {tor_linie}", 1.01, 50.0, 1.95, 0.05)

    news_text_f = st.text_input("News / Ausfälle (optional):", placeholder="z.B. Top-Stürmer verletzt...")
    news_impact_f = st.slider("Auswirkung auf Spielstärke (%):", -25, 25, 0, 5, key="f_slider")

    if st.button("🚀 Fußball-Analyse berechnen", type="primary", use_container_width=True):
        if heimteam == auswaertsteam:
            st.error("Bitte wähle zwei unterschiedliche Teams aus!")
        else:
            if liga_code == "MANUELL":
                exp_h = max((((h_tore_f / h_spiele) + (a_tore_g / a_spiele)) / 2.0) * 1.10, 0.15)
                exp_a = max((((a_tore_f / a_spiele) + (h_tore_g / h_spiele)) / 2.0) * 0.90, 0.15)
            else:
                exp_h = stats[heimteam]['att_h'] * stats[auswaertsteam]['def_a'] * avg_h
                exp_a = stats[auswaertsteam]['att_a'] * stats[heimteam]['def_h'] * avg_a
            
            faktor = news_impact_f / 100.0
            if faktor < 0:
                exp_h *= (1 + faktor)
            elif faktor > 0:
                exp_a *= (1 - faktor)
                
            prob_matrix = dixon_coles_matrix(exp_h, exp_a)
            p1 = np.sum(np.tril(prob_matrix, -1)) * 100
            px = np.sum(np.diag(prob_matrix)) * 100
            p2 = np.sum(np.triu(prob_matrix, 1)) * 100
            p_btts = np.sum(prob_matrix[1:, 1:]) * 100

            alle_linien = {}
            for linie in [0.5, 1.5, 2.5, 3.5, 4.5, 5.5]:
                max_tore = int(linie)
                p_u = sum(prob_matrix[i, j] * 100 for i in range(10) for j in range(10) if i + j <= max_tore)
                alle_linien[linie] = (100 - p_u, p_u)

            st.session_state.letztes_spiel = {
                "liga_code": liga_code, "heim": heimteam, "ausw": auswaertsteam,
                "p1": p1, "px": px, "p2": p2, "p_btts": p_btts,
                "exp_h": exp_h, "exp_a": exp_a, "alle_linien": alle_linien,
                "tor_linie": tor_linie, "q1": q1, "qx": qx, "q2": q2,
                "q_over": q_over, "q_under": q_under
            }

    if "letztes_spiel" in st.session_state:
        ls = st.session_state.letztes_spiel
        st.divider()
        st.subheader(f"📊 Ergebnis: {ls['heim']} vs. {ls['ausw']}")
        
        m1, m2 = st.columns(2)
        m1.metric("Erwartete Tore", f"{ls['exp_h']:.2f} : {ls['exp_a']:.2f}")
        m2.metric("Beide treffen (Ja)", f"{ls['p_btts']:.1f}%")

        alle_wetten = [
            (f"Heimsieg ({ls['heim']})", ls['p1']),
            ("Unentschieden (X)", ls['px']),
            (f"Auswärtssieg ({ls['ausw']})", ls['p2']),
            (f"Doppelte Chance 1X ({ls['heim']} oder X)", ls['p1'] + ls['px']),
            (f"Doppelte Chance X2 (X oder {ls['ausw']})", ls['px'] + ls['p2']),
            ("Über 0,5 Tore", ls['alle_linien'][0.5][0]),
            ("Über 1,5 Tore", ls['alle_linien'][1.5][0]),
            ("Über 2,5 Tore", ls['alle_linien'][2.5][0]),
            ("Unter 2,5 Tore", ls['alle_linien'][2.5][1]),
            ("Unter 3,5 Tore", ls['alle_linien'][3.5][1]),
            ("Unter 4,5 Tore", ls['alle_linien'][4.5][1]),
        ]
        alle_wetten.sort(key=lambda x: x[1], reverse=True)
        
        st.markdown("### 🥇 Top-3 wahrscheinlichste Ereignisse in diesem Spiel")
        for rang, (w_name, w_prob) in enumerate(alle_wetten[:3], 1):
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

        tabellen_daten = []
        for l, vals in ls['alle_linien'].items():
            p_ov, p_un = vals[0], vals[1]
            is_selected = (l == ls['tor_linie'])
            ampel_ov = tor_ampel(p_ov, ls['q_over'] if is_selected else None)
            ampel_un = tor_ampel(p_un, ls['q_under'] if is_selected else None)
            
            tabellen_daten.append({
                "Linie": f"👉 {l} Tore" if is_selected else f"{l} Tore",
                "Über %": f"{p_ov:.1f}%",
                "Faire Quote Über": f"{100/max(p_ov,0.1):.2f}",
                "Ampel Über": ampel_ov,
                "Unter %": f"{p_un:.1f}%",
                "Faire Quote Unter": f"{100/max(p_un,0.1):.2f}",
                "Ampel Unter": ampel_un
            })

        df_linien = pd.DataFrame(tabellen_daten)
        st.dataframe(df_linien, hide_index=True, use_container_width=True)

        st.markdown("### 3. Spielausgang (1X2) im Ampel-Check")
        zeige_ergebnis(f"Heimsieg ({ls['heim']})", ls['p1'], ls['q1'], bankroll)
        zeige_ergebnis("Unentschieden (X)", ls['px'], ls['qx'], bankroll)
        zeige_ergebnis(f"Auswärtssieg ({ls['ausw']})", ls['p2'], ls['q2'], bankroll)

        st.markdown("### 4. Wette in deine Liste übernehmen")
        tipp_optionen = [
            f"1 ({ls['heim']})", "X (Unentschieden)", f"2 ({ls['ausw']})",
            "1X", "X2", f"Über {ls['tor_linie']}", f"Unter {ls['tor_linie']}"
        ]
        tr1, tr2 = st.columns([2, 1])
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

with tab_tennis:
    st.info("Funktioniert für **alle** Turniere bei Betano (ATP, WTA, Challenger, ITF).")
    tc1, tc2 = st.columns(2)
    with tc1:
        sp1_name = st.text_input("Spieler/in 1:", value="Spieler 1")
        sp1_win_belag = st.slider("Siegquote % Belag:", 0, 100, 65, key="t_b1")
        sp1_form10 = st.slider("Siege letzte 10:", 0, 10, 7, key="t_f1")
        sp1_quote = st.number_input("Quote Spieler 1:", 1.01, 50.0, 1.65, 0.05)
    with tc2:
        sp2_name = st.text_input("Spieler/in 2:", value="Spieler 2")
        sp2_win_belag = st.slider("Siegquote % Belag:", 0, 100, 50, key="t_b2")
        sp2_form10 = st.slider("Siege letzte 10:", 0, 10, 5, key="t_f2")
        sp2_quote = st.number_input("Quote Spieler 2:", 1.01, 50.0, 2.20, 0.05)
    news_impact_t = st.slider("Fitness- / News-Einfluss (%):", -25, 25, 0, 5, key="t_slider")
    if st.button("🎾 Tennis-Analyse berechnen", type="primary", use_container_width=True):
        p1_t = min(max(0.6 * (sp1_win_belag / 100.0) + 0.4 * (sp1_form10 / 10.0), 0.05), 0.95)
        p2_t = min(max(0.6 * (sp2_win_belag / 100.0) + 0.4 * (sp2_form10 / 10.0), 0.05), 0.95)
        p_sp1 = min(max(((p1_t - p1_t * p2_t) / (p1_t + p2_t - 2 * p1_t * p2_t) * 100) + news_impact_t, 2.0), 98.0)
        zeige_ergebnis(f"Sieg {sp1_name}", p_sp1, sp1_quote, bankroll)
        zeige_ergebnis(f"Sieg {sp2_name}", 100.0 - p_sp1, sp2_quote, bankroll)

with tab_basket:
    st.info("Funktioniert für **alle** Basketball-Ligen bei Betano.")
    bc1, bc2 = st.columns(2)
    with bc1:
        b_heim = st.text_input("Heimteam:", value="Heimteam")
        h_pts_for = st.number_input("Ø Punkte Heim:", 40.0, 150.0, 88.0, 0.5)
        h_pts_ag = st.number_input("Ø Gegenpunkte Heim:", 40.0, 150.0, 82.0, 0.5)
        b_q1 = st.number_input("Quote Heim:", 1.01, 50.0, 1.60, 0.05)
    with bc2:
        b_ausw = st.text_input("Auswärtsteam:", value="Auswärtsteam")
        a_pts_for = st.number_input("Ø Punkte Auswärts:", 40.0, 150.0, 84.0, 0.5)
        a_pts_ag = st.number_input("Ø Gegenpunkte Auswärts:", 40.0, 150.0, 85.0, 0.5)
        b_q2 = st.number_input("Quote Auswärts:", 1.01, 50.0, 2.30, 0.05)
    line_pts = st.number_input("Punkte-Linie:", 100.0, 280.0, 169.5, 0.5)
    b_q_over = st.number_input("Quote Über Punkte:", 1.01, 20.0, 1.85, 0.05)
    b_q_under = st.number_input("Quote Unter Punkte:", 1.01, 20.0, 1.90, 0.05)
    if st.button("🏀 Basketball-Analyse berechnen", type="primary", use_container_width=True):
        exp_h_b = ((h_pts_for + a_pts_ag) / 2.0) + 1.5
        exp_a_b = ((a_pts_for + h_pts_ag) / 2.0) - 1.0
        prob_bh = norm.cdf((exp_h_b - exp_a_b) / 11.5) * 100
        prob_bo = (1.0 - norm.cdf((line_pts - (exp_h_b + exp_a_b)) / 14.5)) * 100
        zeige_ergebnis(f"Sieg {b_heim}", prob_bh, b_q1, bankroll)
        zeige_ergebnis(f"Sieg {b_ausw}", 100.0 - prob_bh, b_q2, bankroll)
        zeige_ergebnis(f"Über {line_pts} Punkte", prob_bo, b_q_over, bankroll)
        zeige_ergebnis(f"Unter {line_pts} Punkte", 100.0 - prob_bo, b_q_under, bankroll)

with tab_tracker:
    st.subheader("📊 Dein Wett-Dashboard & Trefferquote")
    
    if st.button("🔄 Ergebnisse für europäische Ligen automatisch prüfen", type="primary"):
        for w in st.session_state.wett_liste:
            if w["LigaCode"] != "MANUELL" and w["Status"] == "⏳ Offen":
                try:
                    df_res = lade_rohe_tabelle(w["LigaCode"]).dropna(subset=['FTHG', 'FTAG'])
                    match = df_res[(df_res['HomeTeam'] == w['Heim']) & (df_res['AwayTeam'] == w['Ausw'])]
                    if len(match) > 0:
                        hg, ag = int(match.iloc[-1]['FTHG']), int(match.iloc[-1]['FTAG'])
                        w["Ergebnis"] = f"{hg}:{ag}"
                        tot = hg + ag
                        t = w["Tipp"]
                        gewonnen = (
                            (t.startswith("1 (") and hg > ag) or (t.startswith("X") and hg == ag) or
                            (t.startswith("2 (") and ag > hg) or (t == "1X" and hg >= ag) or
                            (t == "X2" and ag >= hg) or (t.startswith("Über ") and tot > float(t.split(" ")[1])) or
                            (t.startswith("Unter ") and tot < float(t.split(" ")[1]))
                        )
                        w["Status"] = "✅ Gewonnen" if gewonnen else "❌ Verloren"
                except Exception:
                    pass
        st.rerun()

    if len(st.session_state.wett_liste) == 0:
        st.info("Noch keine Wetten gespeichert. Berechne ein Spiel im Fußball-Tab und klicke unten auf 'Zu Meine Wetten hinzufügen'.")
    else:
        alle_daten = ["Alle Daten"] + sorted(list(set(w["Datum"] for w in st.session_state.wett_liste)), reverse=True)
        gew_datum = st.selectbox("📅 Nach Datum filtern:", alle_daten)
        
        gefiltert = [w for w in st.session_state.wett_liste if gew_datum == "Alle Daten" or w["Datum"] == gew_datum]
        
        abgeschlossen = [w for w in gefiltert if w["Status"] in ["✅ Gewonnen", "❌ Verloren"]]
        if abgeschlossen:
            siege = sum(1 for w in abgeschlossen if w["Status"] == "✅ Gewonnen")
            quote_proz = (siege / len(abgeschlossen)) * 100
            avg_quote = np.mean([w["Quote"] for w in abgeschlossen if w["Status"] == "✅ Gewonnen"]) if siege > 0 else 0.0
            
            d1, d2, d3 = st.columns(3)
            d1.metric("Trefferquote", f"{quote_proz:.1f}%")
            d2.metric("Richtige Wetten", f"{siege} von {len(abgeschlossen)}")
            d3.metric("Ø Gewinn-Quote", f"{avg_quote:.2f}")
            st.progress(quote_proz / 100.0)
        else:
            st.caption("Setze mindestens eine Wette auf '✅ Gewonnen' oder '❌ Verloren', um deine Trefferquote zu sehen.")

        st.markdown("### Farbliche Übersicht (Grün = Richtig)")
        df_show = pd.DataFrame(gefiltert)[["Datum", "Spiel", "Tipp", "Quote", "Ergebnis", "Status"]]
        
        def farbe_zeile(row):
            if row["Status"] == "✅ Gewonnen":
                return ["background-color: #d4edda; color: #155724"] * len(row)
            elif row["Status"] == "❌ Verloren":
                return ["background-color: #f8d7da; color: #721c24"] * len(row)
            return [""] * len(row)

        st.dataframe(df_show.style.apply(farbe_zeile, axis=1), hide_index=True, use_container_width=True)

        with st.expander("✏️ Ergebnisse, Status bearbeiten oder Zeilen löschen", expanded=True):
            st.caption("Tipp: Zum Löschen einer Zeile links vor dem Datum das Häkchen setzen und oben rechts auf den Mülleimer klicken.")
            df_all = pd.DataFrame(st.session_state.wett_liste)
            edited_df = st.data_editor(
                df_all[["Datum", "Spiel", "Tipp", "Quote", "Ergebnis", "Status"]],
                column_config={"Status": st.column_config.SelectboxColumn("Status", options=["⏳ Offen", "✅ Gewonnen", "❌ Verloren"])},
                num_rows="dynamic",
                hide_index=True,
                use_container_width=True
            )
            if len(edited_df) != len(st.session_state.wett_liste):
                alte_liste = st.session_state.wett_liste
                neue_liste = []
                for idx, row in edited_df.iterrows():
                    eintrag = alte_liste[idx] if idx < len(alte_liste) else {"LigaCode": "MANUELL", "Heim": "", "Ausw": ""}
                    eintrag.update(row.to_dict())
                    neue_liste.append(eintrag)
                st.session_state.wett_liste = neue_liste
                st.rerun()
            else:
                for idx, row in edited_df.iterrows():
                    st.session_state.wett_liste[idx]["Datum"] = row["Datum"]
                    st.session_state.wett_liste[idx]["Spiel"] = row["Spiel"]
                    st.session_state.wett_liste[idx]["Tipp"] = row["Tipp"]
                    st.session_state.wett_liste[idx]["Quote"] = row["Quote"]
                    st.session_state.wett_liste[idx]["Ergebnis"] = row["Ergebnis"]
                    st.session_state.wett_liste[idx]["Status"] = row["Status"]

        csv_data = df_show.to_csv(index=False).encode('utf-8')
        st.download_button("💾 Gefilterte Liste als Excel/CSV speichern", csv_data, "meine_wetten.csv", "text/csv")
