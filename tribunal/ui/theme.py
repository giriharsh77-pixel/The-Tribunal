"""Tribunal visual theme and editorial CSS."""
from __future__ import annotations

import streamlit as st

PALETTE = {
    "background": "#0B0F14",
    "secondary_background": "#101720",
    "card": "#151D27",
    "gold": "#C9A76A",
    "text": "#F3F0E8",
    "muted": "#A6B1C1",
    "defense": "#739BD0",
    "prosecution": "#D27B77",
    "success": "#4DBA91",
    "warning": "#D6A956",
}

CSS = """
<style>
:root {
  --tribunal-bg: #0B0F14;
  --tribunal-panel: #101720;
  --tribunal-card: #151D27;
  --tribunal-gold: #C9A76A;
  --tribunal-text: #F3F0E8;
  --tribunal-muted: #A6B1C1;
  --tribunal-defense: #739BD0;
  --tribunal-prosecution: #D27B77;
  --tribunal-success: #4DBA91;
  --tribunal-warning: #D6A956;
  --tribunal-line: rgba(201, 167, 106, 0.20);
  --tribunal-serif: "Iowan Old Style", "Palatino Linotype", Palatino, Georgia, serif;
  --tribunal-sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
}
html, body, [class*="css"] { font-family: var(--tribunal-sans); }
.stApp { background: var(--tribunal-bg); color: var(--tribunal-text); }
header[data-testid="stHeader"] {
  background: var(--tribunal-bg) !important;
  border-bottom: 1px solid rgba(201, 167, 106, 0.12);
}
[data-testid="stAppDeployButton"] { display: none !important; }
[data-testid="stMainMenuButton"], [data-testid="stSidebarCollapseButton"] button {
  color: var(--tribunal-muted) !important;
}
[data-testid="stTooltipContent"] {
  background: var(--tribunal-card) !important;
  color: var(--tribunal-text) !important;
  border: 1px solid rgba(201, 167, 106, 0.35);
  border-radius: 8px;
  max-width: min(420px, 82vw);
  box-shadow: 0 10px 24px rgba(0, 0, 0, 0.35);
}
[data-testid="stTooltipContent"] p, [data-testid="stTooltipContent"] div,
[data-testid="stTooltipContent"] span { color: var(--tribunal-text) !important; }
[data-testid="stSidebar"] {
  background: var(--tribunal-panel);
  border-right: 1px solid var(--tribunal-line);
}
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] { gap: 0.65rem; }
h1, h2, h3, .tribunal-serif {
  font-family: var(--tribunal-serif) !important;
  letter-spacing: 0.01em;
  color: var(--tribunal-text);
}
h1 { font-size: clamp(2.0rem, 4vw, 3.3rem); font-weight: 600; line-height: 1.08; }
h2 { font-size: clamp(1.45rem, 2.4vw, 2.0rem); font-weight: 600; }
h3 { font-size: 1.25rem; font-weight: 600; }
p, li, label, [data-testid="stMarkdownContainer"] { color: var(--tribunal-text); line-height: 1.6; }
[data-testid="stCaptionContainer"], .tribunal-muted { color: var(--tribunal-muted) !important; }
a { color: var(--tribunal-gold); }
code, pre { font-family: "SFMono-Regular", Consolas, "Liberation Mono", monospace; }
.stTextInput input, .stSelectbox div[data-baseweb="select"] > div,
.stTextArea textarea, [data-baseweb="input"] {
  background: var(--tribunal-panel) !important;
  color: var(--tribunal-text) !important;
  border-color: rgba(166, 177, 193, 0.25) !important;
}
.stButton button, .stDownloadButton button {
  border-radius: 8px;
  border: 1px solid rgba(201, 167, 106, 0.42);
  background: var(--tribunal-card);
  color: var(--tribunal-text);
  font-weight: 550;
  transition: border-color 120ms ease, background 120ms ease;
}
.stButton button:hover, .stDownloadButton button:hover {
  border-color: var(--tribunal-gold);
  background: #1A2430;
  color: var(--tribunal-text);
}
.stButton button[kind="primary"] {
  background: var(--tribunal-gold);
  border-color: var(--tribunal-gold);
  color: #11161D;
}
.stButton button[kind="primary"]:hover { background: #D8B77C; color: #11161D; }
.stButton button:disabled, .stDownloadButton button:disabled {
  opacity: 0.62;
  background: rgba(21, 29, 39, 0.65);
  border-color: rgba(166, 177, 193, 0.22);
  color: var(--tribunal-muted);
}
.stButton button[kind="primary"]:disabled {
  background: rgba(201, 167, 106, 0.10);
  border-color: rgba(201, 167, 106, 0.25);
  color: rgba(243, 240, 232, 0.6);
}
.stButton button:focus-visible, .stDownloadButton button:focus-visible,
.stCheckbox input:focus-visible, .stRadio input:focus-visible {
  outline: 2px solid var(--tribunal-gold);
  outline-offset: 2px;
}
[data-testid="stVerticalBlockBorderWrapper"] {
  background: var(--tribunal-card);
  border: 1px solid var(--tribunal-line) !important;
  border-radius: 14px !important;
  padding: 1rem 1.05rem;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.18);
}
[data-testid="stExpander"] {
  background: var(--tribunal-card);
  border: 1px solid rgba(166, 177, 193, 0.16);
  border-radius: 10px;
  margin-bottom: 0.55rem;
}
[data-testid="stExpander"] summary { color: var(--tribunal-text); }
.tribunal-eyebrow {
  color: var(--tribunal-gold);
  text-transform: uppercase;
  letter-spacing: 0.16em;
  font-size: 0.72rem;
  font-weight: 700;
  margin-bottom: 0.35rem;
}
.tribunal-subtitle { color: var(--tribunal-muted); font-size: 1.02rem; margin-top: -0.35rem; }
.tribunal-rule { height: 1px; background: var(--tribunal-line); border: 0; margin: 1.1rem 0; }
.tribunal-badge {
  display: inline-flex; align-items: center; gap: 0.35rem;
  border: 1px solid rgba(166, 177, 193, 0.28);
  background: rgba(166, 177, 193, 0.08);
  color: var(--tribunal-text);
  border-radius: 999px; padding: 0.16rem 0.55rem;
  font-size: 0.72rem; font-weight: 650; letter-spacing: 0.02em;
  margin: 0 0.25rem 0.35rem 0; line-height: 1.45;
}
.tribunal-badge.gold { border-color: rgba(201,167,106,0.48); background: rgba(201,167,106,0.10); color: #E4CCA1; }
.tribunal-badge.defense { border-color: rgba(115,155,208,0.5); background: rgba(115,155,208,0.11); color: #A9C3E6; }
.tribunal-badge.prosecution { border-color: rgba(210,123,119,0.5); background: rgba(210,123,119,0.11); color: #E5AFAB; }
.tribunal-badge.success { border-color: rgba(77,186,145,0.5); background: rgba(77,186,145,0.10); color: #8FDCC0; }
.tribunal-badge.warning { border-color: rgba(214,169,86,0.48); background: rgba(214,169,86,0.10); color: #E5CA8F; }
.tribunal-badge.danger { border-color: rgba(210,123,119,0.55); background: rgba(210,123,119,0.12); color: #E7B0AC; }
.tribunal-badge.neutral { color: var(--tribunal-muted); }
.tribunal-meta-grid {
  display: grid; grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 0.75rem; margin: 0.8rem 0;
}
.tribunal-meta-card {
  background: var(--tribunal-card); border: 1px solid rgba(166,177,193,0.16);
  border-radius: 12px; padding: 0.75rem 0.85rem;
}
.tribunal-meta-label {
  color: var(--tribunal-muted); text-transform: uppercase;
  letter-spacing: 0.11em; font-size: 0.67rem; font-weight: 700;
}
.tribunal-meta-value { color: var(--tribunal-text); font-size: 0.96rem; margin-top: 0.2rem; }
.tribunal-question {
  font-family: var(--tribunal-serif); font-size: clamp(1.15rem, 2vw, 1.5rem);
  line-height: 1.45; color: var(--tribunal-text);
}
.tribunal-quote {
  border-left: 2px solid var(--tribunal-gold);
  padding: 0.15rem 0 0.15rem 1rem; margin: 0.65rem 0;
  color: var(--tribunal-text);
}
.tribunal-agent-grid {
  display: grid; grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.8rem; margin: 0.8rem 0;
}
.tribunal-agent-card {
  background: var(--tribunal-card); border: 1px solid rgba(166,177,193,0.16);
  border-radius: 12px; padding: 0.8rem 0.9rem; border-top: 2px solid rgba(166,177,193,0.35);
}
.tribunal-agent-card.defense { border-top-color: var(--tribunal-defense); }
.tribunal-agent-card.prosecution { border-top-color: var(--tribunal-prosecution); }
.tribunal-agent-card.judge { border-top-color: var(--tribunal-gold); }
.tribunal-agent-head { display: flex; align-items: center; gap: 0.6rem; }
.tribunal-monogram {
  width: 34px; height: 34px; border-radius: 50%;
  display: inline-flex; align-items: center; justify-content: center;
  background: rgba(201,167,106,0.12); border: 1px solid rgba(201,167,106,0.35);
  color: #E4CCA1; font-family: var(--tribunal-serif); font-size: 0.83rem; font-weight: 700;
  flex: 0 0 auto;
}
.tribunal-agent-card.defense .tribunal-monogram { background: rgba(115,155,208,0.12); border-color: rgba(115,155,208,0.42); color: #B9D0ED; }
.tribunal-agent-card.prosecution .tribunal-monogram { background: rgba(210,123,119,0.12); border-color: rgba(210,123,119,0.42); color: #E9BCB8; }
.tribunal-agent-name { font-family: var(--tribunal-serif); font-size: 1.02rem; font-weight: 600; color: var(--tribunal-text); }
.tribunal-agent-role { color: var(--tribunal-muted); font-size: 0.75rem; }
.tribunal-agent-stats {
  display: grid; grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.4rem; margin-top: 0.65rem; font-size: 0.74rem;
}
.tribunal-stat-label { color: var(--tribunal-muted); text-transform: uppercase; letter-spacing: 0.08em; font-size: 0.61rem; }
.tribunal-stat-value { color: var(--tribunal-text); margin-top: 0.1rem; }
.tribunal-empty {
  border: 1px dashed rgba(166,177,193,0.28); border-radius: 14px;
  padding: 1.5rem 1.25rem; background: rgba(21,29,39,0.65); margin: 0.9rem 0;
}
.tribunal-empty h3 { margin: 0 0 0.35rem 0; font-size: 1.2rem; }
.tribunal-empty p { color: var(--tribunal-muted); margin: 0; }
.tribunal-sidebar-brand { font-family: var(--tribunal-serif); font-size: 1.55rem; letter-spacing: 0.08em; color: var(--tribunal-text); }
.tribunal-sidebar-sub { color: var(--tribunal-muted); font-size: 0.78rem; line-height: 1.45; margin-top: 0.15rem; }
.tribunal-sidebar-card {
  background: var(--tribunal-card); border: 1px solid rgba(166,177,193,0.14);
  border-radius: 10px; padding: 0.7rem 0.8rem; margin: 0.25rem 0 0.55rem 0;
  font-size: 0.76rem; line-height: 1.45;
}
.tribunal-sidebar-row {
  display: flex; flex-direction: column; gap: 0.08rem;
  padding: 0.28rem 0; border-bottom: 1px solid rgba(166,177,193,0.10);
}
.tribunal-sidebar-row:first-child { padding-top: 0; }
.tribunal-sidebar-row:last-child { padding-bottom: 0; border-bottom: 0; }
.tribunal-sidebar-label {
  color: var(--tribunal-muted); text-transform: uppercase;
  letter-spacing: 0.09em; font-size: 0.6rem; font-weight: 700;
}
.tribunal-sidebar-value {
  color: var(--tribunal-text); font-size: 0.77rem;
  overflow-wrap: anywhere; word-break: break-word;
}
.tribunal-verdict {
  display: inline-block; padding: 0.3rem 0.7rem; border-radius: 8px;
  border: 1px solid rgba(201,167,106,0.55); background: rgba(201,167,106,0.10);
  color: #EAD3AA; font-family: var(--tribunal-serif); font-weight: 600;
  letter-spacing: 0.03em; font-size: 0.95rem;
}
.tribunal-verdict.not-justified { background: rgba(166,177,193,0.09); border-color: rgba(166,177,193,0.45); color: var(--tribunal-text); }
.tribunal-fact-number {
  display: inline-block; min-width: 2rem; color: var(--tribunal-gold);
  font-family: var(--tribunal-serif); font-weight: 700; margin-right: 0.35rem;
}
.tribunal-small { font-size: 0.8rem; color: var(--tribunal-muted); }
.tribunal-divider { border-top: 1px solid rgba(166,177,193,0.16); margin: 0.85rem 0; }
[data-testid="stTabs"] [data-baseweb="tab-list"] { gap: 0.25rem; border-bottom: 1px solid var(--tribunal-line); }
[data-testid="stTabs"] [data-baseweb="tab"] { color: var(--tribunal-muted); font-weight: 600; }
[data-testid="stTabs"] [aria-selected="true"] { color: var(--tribunal-gold) !important; }
[data-testid="stAlert"] { border-radius: 10px; }
[data-testid="stProgressBarTrack"] {
  background-color: rgba(166, 177, 193, 0.20) !important;
  height: 6px !important; border-radius: 999px; overflow: hidden;
}
[data-testid="stProgressBarTrack"] > div {
  background-color: var(--tribunal-gold) !important;
  height: 100%; border-radius: 999px;
}
@media (max-width: 900px) {
  .tribunal-meta-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 700px) {
  .tribunal-meta-grid, .tribunal-agent-grid { grid-template-columns: 1fr; }
  [data-testid="stHorizontalBlock"] { flex-wrap: wrap !important; gap: 0.75rem !important; }
  [data-testid="column"] { flex: 1 1 100% !important; min-width: 100% !important; }
  .block-container { padding-left: 1rem !important; padding-right: 1rem !important; }
  h1 { font-size: 2rem; }
  .tribunal-verdict { font-size: 0.88rem; }
}
</style>
"""


def apply_theme() -> None:
    """Inject the static Tribunal stylesheet (no dynamic or untrusted content)."""
    st.markdown(CSS, unsafe_allow_html=True)
