import streamlit as st
import pandas as pd
import numpy as np
from scipy.stats import poisson, norm

st.set_page_config(page_title="Betano Multi-Sport Profi-Rechner", page_icon="🏆", layout="centered")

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

@st.cache_data(ttl=3600)
def lade_liga_daten(liga_code):
    domain = "https://football-data.co.uk"
    pfad = f"/mmz4281/2627/{liga_code}.csv"
    df = pd.read_csv(domain + pfad)
    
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
    matrix = np.outer(poisson.pmf(range(9), exp_h), poisson.pmf(range(9), exp_a))
    matrix[0, 0] *= max(0, 1 - exp_h * exp_a * rho)
    matrix[0, 1] *= max(0, 1 + exp_h * rho)
    matrix[1, 0] *= max(0, 1 + exp_a * rho)
    matrix[1, 1] *= max(0, 1 - rho)
    matrix /= np.sum(matrix)
    return matrix

st.title("🏆 Multi-Sport Wettanalyse-Tool")
st.caption("Fußball (Alle Ligen weltweit) • Tennis (Alle Touren) • Basketball (Alle Ligen)")

bankroll = st.number_input("💰 Dein Wett-Guthaben / Bankroll (€):", min_value=10.0, value=100.0, step=10.0)

tab_fussball, tab_tennis, tab_basket = st.tabs(["⚽ Fußball", "🎾 Tennis (Alle Touren)", "🏀 Basketball (Alle Ligen)"])

with tab_fussball:
    liga_name = st.selectbox("1. Liga auswählen:", list(LIGEN.keys()))
    liga_code = LIGEN[liga_name]

    if liga_code == "MANUELL":
        st.info("Tipp: Klicke bei Betano auf das kleine **Statistik-Symbol** rechts neben dem Spiel und trage die Ø Tore pro Spiel ein.")
        mc1, mc2 = st.columns(2)
        with mc1:
            heimteam = st.text_input("Heimteam (links/oben):", value="Olympic Azzaweya")
            h_tore_fuer = st.number_input("Ø Geschossene Tore (Heim):", 0.1, 6.0, 1.60, 0.1)
            h_tore_gegen = st.number_input("Ø Kassierte Tore (Heim):", 0.1, 6.0, 0.80, 0.1)
        with mc2:
            auswaertsteam = st.text_input("Auswärtsteam (rechts/unten):", value="Al Madina")
            a_tore_fuer = st.number_input("Ø Geschossene Tore (Auswärts):", 0.1, 6.0, 1.00, 0.1)
            a_tore_gegen = st.number_input("Ø Kassierte Tore (Auswärts):", 0.1, 6.0, 1.40, 0.1)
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
        q1 = st.number_input("Quote 1 (Heim)", min_value=1.01, value=1.70, step=0.05)
    with q_col2:
        qx = st.number_input("Quote X (Unent.)", min_value=1.01, value=3.40, step=0.05)
    with q_col3:
        q2 = st.number_input("Quote 2 (Auswärts)", min_value=1.01, value=4.40, step=0.05)

    t_col1, t_col2 = st.columns(2)
    with t_col1:
        q_over = st.number_input("Quote Über 2,5 Tore", min_value=1.01, value=1.85, step=0.05)
    with t_col2:
        q_under = st.number_input("Quote Unter 2,5 Tore", min_value=1.01, value=1.95, step=0.05)

    st.subheader("3. News, Verletzungen & Sperren")
    news_text_f = st.text_input("Notiz Fußball (optional):", placeholder="z.B. Top-Stürmer verletzt, Rotation...")
    news_impact_f = st.slider("Auswirkung auf Spielstärke (%):", -25, 25, 0, 5, key="f_slider")

    if st.button("🚀 Fußball-Analyse berechnen", type="primary", use_container_width=True):
        if heimteam == auswaertsteam:
            st.error("Bitte wähle zwei unterschiedliche Teams aus!")
        else:
            if liga_code == "MANUELL":
                exp_h = ((h_tore_fuer + a_tore_gegen) / 2.0) * 1.10
                exp_a = ((a_tore_fuer + h_tore_gegen) / 2.0) * 0.90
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
            
            p_under25 = sum(prob_matrix[i, j] * 100 for i in range(9) for j in range(9) if i + j <= 2)
            p_over25 = 100 - p_under25
            p_btts = np.sum(prob_matrix[1:, 1:]) * 100
            
            st.divider()
            st.subheader(f"📊 Ergebnis: {heimteam} vs. {auswaertsteam}")
            m1, m2, m3 = st.columns(3)
            m1.metric("Erwartete Tore", f"{exp_h:.2f} : {exp_a:.2f}")
            m2.metric("Beide treffen (Ja)", f"{p_btts:.1f}%")
            m3.metric("Daten-Modus", "Tore + Schüsse (xG)" if hat_schuesse else "Manuell / Tore")
            
            if news_text_f:
                st.info(f"📰 News ({news_impact_f:+}%): {news_text_f}")
                
            st.markdown("### 1. Spielausgang (1X2)")
            zeige_ergebnis(f"Heimsieg ({heimteam})", p1, q1, bankroll)
            zeige_ergebnis("Unentschieden (X)", px, qx, bankroll)
            zeige_ergebnis(f"Auswärtssieg ({auswaertsteam})", p2, q2, bankroll)
            
            st.markdown("### 2. Tor-Wetten (Über / Unter 2,5)")
            zeige_ergebnis("Über 2,5 Tore", p_over25, q_over, bankroll)
            zeige_ergebnis("Unter 2,5 Tore", p_under25, q_under, bankroll)

with tab_tennis:
    st.info("Funktioniert für **alle** Turniere bei Betano (ATP, WTA, Challenger, ITF, Grand Slams).")
    tour = st.selectbox("Turnier-Kategorie & Belag:", [
        "Hartplatz (Hardcourt) - ATP / WTA / Challenger / ITF",
        "Sandplatz (Clay) - ATP / WTA / Challenger / ITF",
        "Rasen (Grass) - ATP / WTA / Challenger",
        "Halle (Indoor Hard) - ATP / WTA / Challenger"
    ])
    
    tc1, tc2 = st.columns(2)
    with tc1:
        sp1_name = st.text_input("Spieler/in 1 (links/oben):", value="Spieler 1")
        sp1_win_belag = st.slider("Siegquote % auf diesem Belag:", 0, 100, 65, key="t_b1")
        sp1_form10 = st.slider("Siege aus letzten 10 Spielen:", 0, 10, 7, key="t_f1")
        sp1_quote = st.number_input("Betano Quote Spieler 1:", min_value=1.01, value=1.65, step=0.05)
        
    with tc2:
        sp2_name = st.text_input("Spieler/in 2 (rechts/unten):", value="Spieler 2")
        sp2_win_belag = st.slider("Siegquote % auf diesem Belag:", 0, 100, 50, key="t_b2")
        sp2_form10 = st.slider("Siege aus letzten 10 Spielen:", 0, 10, 5, key="t_f2")
        sp2_quote = st.number_input("Betano Quote Spieler 2:", min_value=1.01, value=2.20, step=0.05)

    news_text_t = st.text_input("Tennis-News / Fitness (optional):", placeholder="z.B. Gestern 3-Satz-Match, angeschlagen...")
    news_impact_t = st.slider("Fitness- / News-Einfluss (%):", -25, 25, 0, 5, key="t_slider")

    if st.button("🎾 Tennis-Analyse berechnen", type="primary", use_container_width=True):
        power1 = min(max(0.6 * (sp1_win_belag / 100.0) + 0.4 * (sp1_form10 / 10.0), 0.05), 0.95)
        power2 = min(max(0.6 * (sp2_win_belag / 100.0) + 0.4 * (sp2_form10 / 10.0), 0.05), 0.95)
        
        p_sp1 = (power1 - power1 * power2) / (power1 + power2 - 2 * power1 * power2) * 100
        p_sp1 = min(max(p_sp1 + news_impact_t, 2.0), 98.0)
        p_sp2 = 100.0 - p_sp1
        
        p_set1 = (p_sp1 / 100.0) ** 0.72
        p_2_0_sp1 = (p_set1 ** 2) * 100
        p_2_0_sp2 = ((1 - p_set1) ** 2) * 100
        p_3_saetze = 100 - p_2_0_sp1 - p_2_0_sp2

        st.divider()
        st.subheader(f"🎾 Ergebnis: {sp1_name} vs. {sp2_name}")
        m1, m2, m3 = st.columns(3)
        m1.metric(f"2:0 Sätze ({sp1_name})", f"{p_2_0_sp1:.1f}%")
        m2.metric("3 Sätze (Über 2,5 Sätze)", f"{p_3_saetze:.1f}%")
        m3.metric(f"2:0 Sätze ({sp2_name})", f"{p_2_0_sp2:.1f}%")
        
        if news_text_t:
            st.info(f"📰 Info ({news_impact_t:+}%): {news_text_t}")
        zeige_ergebnis(f"Sieg {sp1_name}", p_sp1, sp1_quote, bankroll)
        zeige_ergebnis(f"Sieg {sp2_name}", p_sp2, sp2_quote, bankroll)

with tab_basket:
    st.info("Funktioniert für **alle** Basketball-Ligen bei Betano (NBA, EuroLeague, BBL, Spanien, Türkei usw.).")
    bc1, bc2 = st.columns(2)
    with bc1:
        b_heim = st.text_input("Heimteam (links/oben):", value="Heimteam")
        h_pts_for = st.number_input("Ø Erzielte Punkte (Heim):", 40.0, 150.0, 88.0, 0.5)
        h_pts_ag = st.number_input("Ø Kassierte Punkte (Heim):", 40.0, 150.0, 82.0, 0.5)
        b_q1 = st.number_input("Betano Sieg-Quote Heim (inkl. VL):", 1.01, 50.0, 1.60, 0.05)
        
    with bc2:
        b_ausw = st.text_input("Auswärtsteam (rechts/unten):", value="Auswärtsteam")
        a_pts_for = st.number_input("Ø Erzielte Punkte (Auswärts):", 40.0, 150.0, 84.0, 0.5)
        a_pts_ag = st.number_input("Ø Kassierte Punkte (Auswärts):", 40.0, 150.0, 85.0, 0.5)
        b_q2 = st.number_input("Betano Sieg-Quote Auswärts (inkl. VL):", 1.01, 50.0, 2.30, 0.05)

    st.subheader("Gesamtpunkte (Über / Unter) & News")
    bp1, bp2, bp3 = st.columns(3)
    with bp1:
        line_pts = st.number_input("Betano Punkte-Linie:", 100.0, 280.0, 169.5, 0.5)
    with bp2:
        b_q_over = st.number_input("Quote Über Punkte:", 1.01, 20.0, 1.85, 0.05)
    with bp3:
        b_q_under = st.number_input("Quote Unter Punkte:", 1.01, 20.0, 1.90, 0.05)

    news_text_b = st.text_input("Basketball-News / Ausfälle (optional):", placeholder="z.B. Top-Scorer verletzt...")
    news_impact_b = st.slider("Punkte-Anpassung (Heim vs. Auswärts):", -15, 15, 0, 1, key="b_slider")

    if st.button("🏀 Basketball-Analyse berechnen", type="primary", use_container_width=True):
        exp_pts_h = ((h_pts_for + a_pts_ag) / 2.0) + 1.5
        exp_pts_a = ((a_pts_for + h_pts_ag) / 2.0) - 1.0
        
        if news_impact_b < 0:
            exp_pts_h += news_impact_b
        elif news_impact_b > 0:
            exp_pts_a -= news_impact_b
            
        exp_diff = exp_pts_h - exp_pts_a
        exp_total = exp_pts_h + exp_pts_a
        
        prob_b_heim = norm.cdf(exp_diff / 11.5) * 100
        prob_b_ausw = 100.0 - prob_b_heim
        prob_b_over = (1.0 - norm.cdf((line_pts - exp_total) / 14.5)) * 100
        prob_b_under = 100.0 - prob_b_over

        st.divider()
        st.subheader(f"🏀 Ergebnis: {b_heim} vs. {b_ausw}")
        m1, m2, m3 = st.columns(3)
        m1.metric("Erwartetes Ergebnis", f"{exp_pts_h:.1f} : {exp_pts_a:.1f}")
        m2.metric("Erwartete Gesamtpunkte", f"{exp_total:.1f} Pkt")

        m3.metric("Erwarteter Vorsprung", f"{b_heim if exp_diff >= 0 else b_ausw} +{abs(exp_diff):.1f}")
        
        if news_text_b:
            st.info(f"📰 News ({news_impact_b:+} Pkt): {news_text_b}")
            
        st.markdown("### 1. Spielsieger (inkl. Verlängerung)")
        zeige_ergebnis(f"Sieg {b_heim}", prob_b_heim, b_q1, bankroll)
        zeige_ergebnis(f"Sieg {b_ausw}", prob_b_ausw, b_q2, bankroll)
        
        st.markdown(f"### 2. Gesamtpunkte (Linie: {line_pts})")
        zeige_ergebnis(f"Über {line_pts} Punkte", prob_b_over, b_q_over, bankroll)
        zeige_ergebnis(f"Unter {line_pts} Punkte", prob_b_under, b_q_under, bankroll)

