"""Streamlit Application Entry Point for MITHILANCHAL AI.

MITHILANCHAL AI — Personal Task Agent
Homingo Hackathon (Track A3: A personal staff for everyone)
"""

import streamlit as st
from ui.dashboard import render_dashboard

st.set_page_config(
    page_title="MITHILANCHAL AI — Personal Task Agent",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="collapsed",
)


def main() -> None:
    """Launch the main dashboard interface."""
    render_dashboard()


if __name__ == "__main__":
    main()
