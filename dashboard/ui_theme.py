from __future__ import annotations

import html
from typing import Any

import streamlit as st


def apply_astra_dashboard_theme() -> None:
    """
    ASTRA Sleek Minimalist SaaS Visual System (Onverre-inspired).

    Design principles:
    - Airy off-white canvas (#F8FAFC) with pure white (#FFFFFF) card surfaces
    - Crisp hairline borders (#E2E8F0) and generous negative space
    - Deep slate typography (#0F172A / #334155 / #64748B) with tabular numbers
    - Restrained cobalt blue (#2563EB) primary accent + semantic status colors
    - Native Streamlit sidebar + top navigation bar with reliable st.page_link routing
    """

    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap');

        :root {
            --astra-canvas: #f8fafc;
            --astra-card: #ffffff;
            --astra-card-subtle: #f1f5f9;
            --astra-line: #e2e8f0;
            --astra-line-soft: #f1f5f9;

            --astra-ink: #0f172a;
            --astra-text: #334155;
            --astra-muted: #64748b;

            --astra-accent: #2563eb;
            --astra-accent-hover: #1d4ed8;
            --astra-accent-bg: #eff6ff;

            /* Backwards-compatible token aliases */
            --astra-orange: #2563eb;
            --astra-orange-hover: #1d4ed8;
            --astra-orange-bg: #eff6ff;
            --astra-olive: #059669;
            --astra-olive-bg: #ecfdf5;
            --astra-rust: #dc2626;
            --astra-rust-bg: #fef2f2;
            --astra-amber: #d97706;
            --astra-amber-bg: #fffbeb;
            --astra-slate: #475569;
            --astra-slate-bg: #f1f5f9;

            --astra-radius: 10px;
            --astra-radius-sm: 6px;
            --astra-shadow: 0 1px 3px rgba(15, 23, 42, 0.04), 0 1px 2px rgba(15, 23, 42, 0.02);
            --astra-shadow-hover: 0 4px 12px rgba(15, 23, 42, 0.06);
        }

        /* ---------- Minimalist Chrome ---------- */
        #MainMenu, footer {
            visibility: hidden !important;
        }

        header[data-testid="stHeader"] {
            background: rgba(248, 250, 252, 0.85) !important;
            backdrop-filter: blur(8px);
            border-bottom: 1px solid var(--astra-line-soft);
        }

        .stApp {
            background-color: var(--astra-canvas) !important;
            color: var(--astra-text) !important;
        }

        .block-container {
            max-width: 1360px !important;
            margin: 0 auto !important;
            padding-top: 1.5rem !important;
            padding-bottom: 3.5rem !important;
            padding-left: 2rem !important;
            padding-right: 2rem !important;
        }

        html, body, [class*="css"], .stApp {
            font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif !important;
            -webkit-font-smoothing: antialiased !important;
            color: var(--astra-text) !important;
        }

        code, pre, .astra-kpi-value, .astra-kpi-unit, .astra-tag, .astra-status-badge {
            font-family: "JetBrains Mono", "SF Mono", Menlo, Consolas, monospace !important;
            font-feature-settings: "tnum" 1, "zero" 1;
        }

        h1, h2, h3, h4 {
            color: var(--astra-ink) !important;
            letter-spacing: -0.025em !important;
            font-weight: 600 !important;
        }

        /* ---------- Sleek Sidebar ---------- */
        section[data-testid="stSidebar"] {
            background-color: var(--astra-card) !important;
            border-right: 1px solid var(--astra-line) !important;
        }

        section[data-testid="stSidebar"] .block-container {
            padding-top: 1.5rem !important;
            padding-left: 1rem !important;
            padding-right: 1rem !important;
        }

        /* ---------- Top Navigation Pills ---------- */
        [data-testid="stPageLink-NavLink"] {
            border-radius: 9999px !important;
            padding: 0.35rem 0.75rem !important;
            font-size: 0.82rem !important;
            font-weight: 500 !important;
            white-space: nowrap !important;
            color: var(--astra-text) !important;
            transition: background-color 140ms ease, color 140ms ease !important;
        }

        [data-testid="stPageLink-NavLink"]:hover {
            background-color: var(--astra-card-subtle) !important;
            color: var(--astra-ink) !important;
        }

        /* ---------- Sleek Cards & Metrics ---------- */
        [data-testid="stMetric"] {
            background: var(--astra-card) !important;
            border: 1px solid var(--astra-line) !important;
            border-radius: var(--astra-radius) !important;
            padding: 1rem 1.15rem !important;
            box-shadow: var(--astra-shadow) !important;
        }

        [data-testid="stMetricLabel"] {
            font-size: 0.78rem !important;
            font-weight: 500 !important;
            color: var(--astra-muted) !important;
            text-transform: uppercase !important;
            letter-spacing: 0.04em !important;
        }

        [data-testid="stMetricValue"] {
            font-size: 1.65rem !important;
            font-weight: 600 !important;
            color: var(--astra-ink) !important;
            font-variant-numeric: tabular-nums !important;
        }

        .astra-card, .astra-kpi {
            background: var(--astra-card);
            border: 1px solid var(--astra-line);
            border-radius: var(--astra-radius);
            padding: 1.25rem 1.35rem;
            box-shadow: var(--astra-shadow);
            transition: box-shadow 160ms ease, border-color 160ms ease;
        }

        .astra-card:hover, .astra-kpi:hover {
            box-shadow: var(--astra-shadow-hover);
            border-color: #cbd5e1;
        }

        .astra-kpi-label {
            font-size: 0.75rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: var(--astra-muted);
            margin-bottom: 0.35rem;
        }

        .astra-kpi-value {
            font-size: 1.75rem;
            font-weight: 600;
            color: var(--astra-ink);
            line-height: 1.2;
        }

        .astra-kpi-sub {
            font-size: 0.8rem;
            color: var(--astra-muted);
            margin-top: 0.35rem;
        }

        /* ---------- Sleek Top Header & Section Headers ---------- */
        .astra-topbar, .astra-industrial-header {
            background: var(--astra-card);
            border: 1px solid var(--astra-line);
            border-radius: var(--astra-radius);
            padding: 1.35rem 1.5rem;
            margin-bottom: 1.25rem;
            box-shadow: var(--astra-shadow);
        }

        .astra-brand-row, .astra-header-top {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 1rem;
            flex-wrap: wrap;
            margin-bottom: 0.5rem;
        }

        .astra-brand-kicker, .astra-header-eyebrow {
            font-size: 0.72rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: var(--astra-accent);
        }

        .astra-title, .astra-header-title {
            font-size: 1.6rem;
            font-weight: 600;
            color: var(--astra-ink);
            letter-spacing: -0.025em;
            margin: 0.15rem 0 0.3rem 0;
        }

        .astra-subtitle, .astra-header-subtitle {
            font-size: 0.92rem;
            color: var(--astra-muted);
            margin: 0;
            line-height: 1.5;
        }

        .astra-section-head {
            display: flex;
            align-items: baseline;
            justify-content: space-between;
            border-bottom: 1px solid var(--astra-line);
            padding-bottom: 0.5rem;
            margin: 1.5rem 0 1rem 0;
        }

        .astra-section-title {
            font-size: 1.05rem;
            font-weight: 600;
            color: var(--astra-ink);
        }

        .astra-section-meta {
            font-size: 0.8rem;
            color: var(--astra-muted);
        }

        /* ---------- Pills & Badges ---------- */
        .astra-tag, .astra-status-badge {
            display: inline-flex;
            align-items: center;
            gap: 0.35rem;
            padding: 0.2rem 0.6rem;
            border-radius: 9999px;
            font-size: 0.72rem;
            font-weight: 500;
            background: var(--astra-card-subtle);
            color: var(--astra-text);
            border: 1px solid var(--astra-line);
        }

        .astra-tag-ok, .astra-badge-olive {
            background: var(--astra-olive-bg);
            color: var(--astra-olive);
            border-color: #a7f3d0;
        }

        .astra-tag-warn, .astra-badge-orange {
            background: var(--astra-accent-bg);
            color: var(--astra-accent);
            border-color: #bfdbfe;
        }

        .astra-tag-risk, .astra-badge-rust {
            background: var(--astra-rust-bg);
            color: var(--astra-rust);
            border-color: #fecaca;
        }

        .astra-tag-neutral, .astra-badge-slate {
            background: var(--astra-card-subtle);
            color: var(--astra-muted);
            border: 1px solid var(--astra-line);
        }

        /* ---------- Banners & Demo Steps ---------- */
        .astra-banner {
            background: var(--astra-card);
            border: 1px solid var(--astra-line);
            border-left: 3px solid var(--astra-accent);
            border-radius: var(--astra-radius-sm);
            padding: 0.85rem 1.1rem;
            margin-bottom: 1rem;
            font-size: 0.875rem;
            color: var(--astra-text);
        }

        .astra-step {
            background: var(--astra-card);
            border: 1px solid var(--astra-line);
            border-radius: var(--astra-radius);
            padding: 1rem 1.15rem;
            height: 100%;
            box-shadow: var(--astra-shadow);
        }

        .astra-step-num {
            font-size: 0.72rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: var(--astra-accent);
            margin-bottom: 0.3rem;
        }

        .astra-step-title {
            font-size: 0.95rem;
            font-weight: 600;
            color: var(--astra-ink);
            margin-bottom: 0.25rem;
        }

        .astra-step-desc {
            font-size: 0.84rem;
            color: var(--astra-muted);
            line-height: 1.45;
        }

        /* ---------- Buttons & Inputs ---------- */
        .stButton > button {
            border-radius: var(--astra-radius-sm) !important;
            font-weight: 500 !important;
            font-size: 0.875rem !important;
            padding: 0.45rem 1rem !important;
            transition: all 140ms ease !important;
            border: 1px solid var(--astra-line) !important;
        }

        .stButton > button[kind="primary"] {
            background-color: var(--astra-accent) !important;
            border-color: var(--astra-accent) !important;
            color: #ffffff !important;
        }

        .stButton > button[kind="primary"]:hover {
            background-color: var(--astra-accent-hover) !important;
            border-color: var(--astra-accent-hover) !important;
        }

        /* ---------- Tabs ---------- */
        .stTabs [data-baseweb="tab-list"] {
            gap: 0.25rem;
            border-bottom: 1px solid var(--astra-line);
            background: transparent;
        }

        .stTabs [data-baseweb="tab"] {
            border-radius: var(--astra-radius-sm) var(--astra-radius-sm) 0 0;
            padding: 0.55rem 1rem;
            font-size: 0.875rem;
            font-weight: 500;
            color: var(--astra-muted);
        }

        .stTabs [aria-selected="true"] {
            color: var(--astra-accent) !important;
            border-bottom: 2px solid var(--astra-accent) !important;
        }

        /* ---------- Dataframes & Expanders ---------- */
        [data-testid="stDataFrame"], .stDataFrame {
            border: 1px solid var(--astra-line) !important;
            border-radius: var(--astra-radius) !important;
            overflow: hidden;
        }

        [data-testid="stExpander"] {
            background: var(--astra-card) !important;
            border: 1px solid var(--astra-line) !important;
            border-radius: var(--astra-radius) !important;
        }

        /* ---------- Single Unified Bklit Card Enclosure ---------- */
        [data-testid="stVerticalBlockBorderWrapper"] {
            background: #ffffff !important;
            border: 1px solid #e2e8f0 !important;
            border-radius: 18px !important;
            padding: 1.15rem 1.35rem 0.85rem 1.35rem !important;
            box-shadow: 0 4px 20px -2px rgba(15, 23, 42, 0.05), 0 2px 6px -1px rgba(15, 23, 42, 0.02) !important;
            margin-bottom: 1rem !important;
            transition: box-shadow 0.2s ease, transform 0.2s ease !important;
        }

        [data-testid="stVerticalBlockBorderWrapper"]:hover {
            box-shadow: 0 10px 28px -4px rgba(15, 23, 42, 0.08) !important;
        }

        [data-testid="stPlotlyChart"] {
            background: transparent !important;
            border: none !important;
            box-shadow: none !important;
            padding: 0 !important;
            margin: 0 !important;
            overflow: hidden;
            max-width: 100%;
        }

        /* ---------- Bklit UI Visual Components ---------- */
        .bklit-card {
            background: #ffffff !important;
            border: 1px solid #e2e8f0 !important;
            border-radius: 18px !important;
            padding: 1.25rem 1.4rem !important;
            box-shadow: 0 4px 20px -2px rgba(15, 23, 42, 0.05), 0 2px 6px -1px rgba(15, 23, 42, 0.02) !important;
            margin-bottom: 1.25rem !important;
            transition: box-shadow 0.2s ease, transform 0.2s ease !important;
        }

        .bklit-card:hover {
            box-shadow: 0 10px 28px -4px rgba(15, 23, 42, 0.08) !important;
        }

        .bklit-card-head {
            display: flex !important;
            align-items: center !important;
            justify-content: space-between !important;
            margin-bottom: 0.75rem !important;
        }

        .bklit-card-title {
            font-size: 0.95rem !important;
            font-weight: 600 !important;
            color: #0f172a !important;
            letter-spacing: -0.01em !important;
        }

        .bklit-card-subtitle {
            font-size: 0.75rem !important;
            color: #64748b !important;
        }

        .bklit-badge-dark {
            background: #0f172a !important;
            color: #ffffff !important;
            border-radius: 8px !important;
            padding: 4px 10px !important;
            font-size: 0.75rem !important;
            font-weight: 600 !important;
            font-family: "JetBrains Mono", monospace !important;
            display: inline-flex !important;
            align-items: center !important;
            gap: 6px !important;
            box-shadow: 0 2px 8px rgba(15, 23, 42, 0.18) !important;
        }

        .bklit-telemetry-chip {
            background: #ffffff !important;
            border: 1px solid #e2e8f0 !important;
            border-radius: 9999px !important;
            padding: 5px 14px !important;
            font-size: 0.8rem !important;
            font-weight: 500 !important;
            display: inline-flex !important;
            align-items: center !important;
            gap: 8px !important;
            color: #334155 !important;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04) !important;
        }

        .bklit-welcome-title {
            font-size: 1.65rem !important;
            font-weight: 700 !important;
            color: #0f172a !important;
            letter-spacing: -0.025em !important;
            margin-bottom: 0.2rem !important;
        }

        .bklit-welcome-sub {
            font-size: 0.85rem !important;
            color: #64748b !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def apply_astra_theme(page_label: str | None = None) -> None:
    """Apply the sleek ASTRA theme across subpages."""
    del page_label
    apply_astra_dashboard_theme()


def render_astra_sidebar(active_page: str = "dashboard") -> None:
    """
    Render both a clean native sidebar and a sleek horizontal top navigation bar
    using native st.page_link() so every section opens reliably in 1 click.
    """
    active_norm = (active_page or "dashboard").lower().strip()

    # 1. Clean Native Sidebar
    with st.sidebar:
        st.markdown(
            """
            <div style="padding: 0.25rem 0 0.75rem 0; border-bottom: 1px solid #e2e8f0; margin-bottom: 0.75rem;">
                <div style="font-size: 1.05rem; font-weight: 700; color: #0f172a; letter-spacing: -0.02em;">ASTRA</div>
                <div style="font-size: 0.75rem; color: #64748b;">Supply Chain Resilience</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.page_link("app.py", label="Command Center", icon=":material/dashboard:")
        st.page_link("pages/1_Data_Explorer.py", label="Data Explorer", icon=":material/database:")
        st.page_link("pages/2_Scenario_Lab.py", label="Scenario Lab & MILP", icon=":material/science:")
        st.page_link("pages/3_Governance.py", label="Governance & Trust", icon=":material/verified_user:")

        st.markdown(
            """
            <div style="margin-top: 1.5rem; padding: 0.75rem; background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; font-size: 0.75rem; color: #475569;">
                <div style="font-weight: 600; color: #0f172a; margin-bottom: 0.2rem;">Advisory Mode</div>
                Human-in-the-loop gate active. Zero autonomous execution.
            </div>
            """,
            unsafe_allow_html=True,
        )

    # 2. Sleek Top Horizontal Navigation Bar (always visible even when sidebar is collapsed)
    nav_cols = st.columns([1.8, 1.25, 1.35, 1.35, 1.25, 1.1])
    with nav_cols[0]:
        st.markdown(
            "<div style='font-weight:700; font-size:0.95rem; color:#0f172a; padding-top:0.38rem; letter-spacing:-0.02em; white-space:nowrap;'>ASTRA <span style='color:#64748b; font-weight:500; font-size:0.78rem;'>v1.5</span></div>",
            unsafe_allow_html=True,
        )
    with nav_cols[1]:
        st.page_link("app.py", label="Overview", use_container_width=True)
    with nav_cols[2]:
        st.page_link("pages/1_Data_Explorer.py", label="Data Explorer", use_container_width=True)
    with nav_cols[3]:
        st.page_link("pages/2_Scenario_Lab.py", label="Scenario Lab", use_container_width=True)
    with nav_cols[4]:
        st.page_link("pages/3_Governance.py", label="Governance", use_container_width=True)
    with nav_cols[5]:
        badge_text = "ADVISORY"
        if active_norm in ("scenario_lab", "scenario", "lab", "02"):
            badge_text = "HUMAN GATE"
        st.markdown(
            f"<div style='text-align:right; padding-top:0.35rem;'><span class='astra-tag astra-tag-ok'>{badge_text}</span></div>",
            unsafe_allow_html=True,
        )
    st.markdown("<hr style='margin: 0.35rem 0 1rem 0; border: none; border-top: 1px solid #e2e8f0;' />", unsafe_allow_html=True)


def format_entity_id(raw_id: Any) -> str:
    """Format raw numeric/string IDs cleanly for display."""
    if raw_id is None:
        return "—"
    s = str(raw_id).strip()
    if s.endswith(".0"):
        s = s[:-2]
    return s or "—"


def get_floating_dash_html(active_page: str = "dashboard") -> str:
    """Minimal footer status bar (replaces legacy floating dock)."""
    del active_page
    return (
        "<div style='margin-top:2rem; padding-top:0.75rem; border-top:1px solid #e2e8f0; "
        "display:flex; justify-content:space-between; font-size:0.75rem; color:#64748b;'>"
        "<span>ASTRA Supply Chain Intelligence</span>"
        "<span>Advisory Decision Support · Human Sign-Off Required</span>"
        "</div>"
    )


def render_floating_dash(active_page: str = "dashboard") -> None:
    """Render minimal footer status bar without obstructing page content."""
    st.markdown(get_floating_dash_html(active_page), unsafe_allow_html=True)


def render_industrial_header(
    title: str = "ASTRA",
    subtitle: str = "",
    eyebrow: str = "ASTRA",
    badge_text: str = "ADVISORY",
    badge_tone: str = "olive",
    section_code: str | None = None,
    model_version: str | None = None,
    status_label: str | None = None,
    status_ok: bool = True,
    flow_line: str | None = None,
    **kwargs: Any,
) -> None:
    """Render a clean, Onverre-inspired page header card with optional enterprise metadata."""
    del kwargs
    display_eyebrow = section_code or eyebrow
    display_badge = status_label or badge_text

    if not status_ok:
        badge_cls = "astra-tag-risk"
    else:
        tone_map = {
            "olive": "astra-tag-ok",
            "orange": "astra-tag-warn",
            "rust": "astra-tag-risk",
        }
        badge_cls = tone_map.get(badge_tone, "astra-tag-ok")

    model_pill = (
        f"<span class='astra-tag astra-tag-neutral' style='margin-right:0.4rem;'>{html.escape(model_version)}</span>"
        if model_version
        else ""
    )

    flow_markup = (
        f"<div style='margin-top:0.6rem; padding-top:0.55rem; border-top:1px solid #f1f5f9; font-size:0.75rem; color:#64748b;'>{html.escape(flow_line)}</div>"
        if flow_line
        else ""
    )

    st.markdown(
        f"""
        <div class="astra-industrial-header">
            <div class="astra-header-top">
                <span class="astra-header-eyebrow">{html.escape(display_eyebrow)}</span>
                <div>
                    {model_pill}
                    <span class="astra-tag {badge_cls}">{html.escape(display_badge)}</span>
                </div>
            </div>
            <h1 class="astra-header-title">{html.escape(title)}</h1>
            <p class="astra-header-subtitle">{html.escape(subtitle)}</p>
            {flow_markup}
        </div>
        """,
        unsafe_allow_html=True,
    )
