import streamlit as st
import pandas as pd
import numpy as np
from scipy.stats import poisson

# Seiten-Einstellungen für Handy & PC
st.set_page_config(page_title="Betano Value & Profi-Rechner", page_icon="⚽", layout="centered")

LIGEN = {
    "Deutschland - 1. Bundesliga": "D1",
    "Deutschland - 2. Bundesliga": "D2",
    "England - Premier League": "E0",
    "England - Championship": "E1",
    "England - League One": "E2",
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

@st.cache_data(ttl=3600)  # Aktualisiert die Daten automatisch jede Stunde
def lade_liga_daten(liga_code):
    domain = "https://football-data.co.uk"
    pfad = f"/mmz4281/2627/{liga_code}.csv"
    url = domain + pfad
    df = pd.read_csv(url)
    
    # Prüfen, ob Torschuss-Daten (HST/AST) in dieser Liga vorhanden sind
    hat_schuesse = 'HST' in df.columns and 'AST' in df.columns
    spalten = ['HomeTeam', 'AwayTeam', 'FTHG', 'FTAG'] + (['HST', 'AST'] if hat_schuesse else [])
    df = df[spalten].dropna()
    
    # Aktuelle Form stärker gewichten (letzte 25% der Spiele zählen 1.5-fach)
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
        
        # Torschüsse aufs Tor einrechnen (70% Tore + 30% Torschüsse = xG-Annäherung)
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
    # Dixon-Coles-Korrektur für knappe Ergebnisse (0:0, 1:0, 0:1, 1:1)
    matrix = np.outer(poisson.pmf(range(9), exp_h), poisson.pmf(range(9), exp_a))
    
    matrix[0, 0] *= max(0, 1 - exp_h * exp_a * rho)
    matrix[0, 1] *= max(0, 1 + exp_h * rho)
    matrix[1, 0] *= max(0, 1 + exp_a * rho)
    matrix[1, 1] *= max(0, 1 - rho)
    
    matrix /= np.sum(matrix)
    return matrix

# --- WEBSEITEN-OBERFLÄCHE ---
st.title("⚽ Profi Wettanalyse-Tool")
st.caption("Inkl. Form-Gewichtung, Torschuss-xG, Dixon-Coles-Korrektur & Einsatz-Rechner")

bankroll = st.number_input("💰 Dein Wett-Guthaben / Bankroll (€):", min_value=10.0, value=100.0, step=10.0)

liga_name = st.selectbox("1. Liga auswählen:", list(LIGEN.keys()))
stats, avg_h, avg_a, teams, hat_schuesse = lade_liga_daten(LIGEN[liga_name])

col1, col2 = st.columns(2)
with col1:
    heimteam = st.selectbox("Heimteam (links/oben):", teams, index=0)
with col2:
    auswaertsteam = st.selectbox("Auswärtsteam (rechts/unten):", teams, index=1 if len(teams) > 1 else 0)

st.subheader("2. Betano-Quoten eingeben")
q_col1, q_col2, q_col3 = st.columns(3)
with q_col1:
    q1 = st.number_input("Quote 1 (Heim)", min_value=1.01, value=1.80, step=0.05)
with q_col2:
    qx = st.number_input("Quote X (Unent.)", min_value=1.01, value=3.50, step=0.05)
with q_col3:
    q2 = st.number_input("Quote 2 (Auswärts)", min_value=1.01, value=4.20, step=0.05)

t_col1, t_col2 = st.columns(2)
with t_col1:
    q_over = st.number_input("Quote Über 2,5 Tore", min_value=1.01, value=1.85, step=0.05)
with t_col2:
    q_under = st.number_input("Quote Unter 2,5 Tore", min_value=1.01, value=1.95, step=0.05)

st.subheader("3. News, Verletzungen & Sperren")
news_text = st.text_input("Notiz (optional):", placeholder="z.B. Top-Stürmer verletzt, wichtige Rotation...")
news_impact = st.slider(
    "Auswirkung auf Spielstärke (%):",
    min_value=-25, max_value=25, value=0, step=5,
    help="Negativ (-10%) = Heimteam geschwächt | Positiv (+10%) = Auswärtsteam geschwächt"
)

def zeige_ergebnis(titel, prob, quote):
    faire_quote = 100 / prob if prob > 0 else 99.0
    ev = ((prob / 100) * quote - 1) * 100
    
    # Einsatz-Empfehlung (Viertel-Kelly / Maximal 5% der Bankroll)
    p = prob / 100.0
    b = quote - 1.0
    kelly = ((b * p) - (1 - p)) / b if b > 0 else 0
    empf_prozent = min(max(kelly * 0.25 * 100, 0), 5.0)
    
    if emp_prozent == 0 and prob >= 52.0 and ev >= -15.0:
        empf_prozent = 2.0
    einsatz_euro = (bankroll * empf_prozent) / 100.0

    # Ampel-Logik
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

if st.button("🚀 Komplett-Analyse berechnen", type="primary", use_container_width=True):
    if heimteam == auswaertsteam:
        st.error("Bitte wähle zwei unterschiedliche Teams aus!")
    else:
        exp_h = stats[heimteam]['att_h'] * stats[auswaertsteam]['def_a'] * avg_h
        exp_a = stats[auswaertsteam]['att_a'] * stats[heimteam]['def_h'] * avg_a
        
        faktor = news_impact / 100.0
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
        m3.metric("Daten-Qualität", "Tore + Schüsse (xG)" if hat_schuesse else "Nur Tore")
        
        if news_text:
            st.info(f"📰 Berücksichtigte News ({news_impact:+}%): {news_text}")
            
        st.markdown("### 1. Spielausgang (1X2)")
        zeige_ergebnis(f"Heimsieg ({heimteam})", p1, q1)
        zeige_ergebnis("Unentschieden (X)", px, qx)
        zeige_ergebnis(f"Auswärtssieg ({auswaertsteam})", p2, q2)
        
        st.markdown("### 2. Tor-Wetten (Über / Unter 2,5)")
        zeige_ergebnis("Über 2,5 Tore", p_over25, q_over)
        zeige_ergebnis("Unter 2,5 Tore", p_under25, q_under)
