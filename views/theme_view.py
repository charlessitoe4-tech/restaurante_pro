from pathlib import Path
import customtkinter as ctk

from database.db import BASE_DIR

TEMA_FILE = BASE_DIR / "database" / "tema.txt"

PALETAS = {
    "dark": {
        "mode": "dark",
        "bg_app": "#14161F",
        "bg_sidebar": "#1B1F2C",
        "bg_card": "#1E2230",
        "bg_surface": "#262B3D",
        "hover_nav": "#282E42",
        "text_main": "#E2E8F0",
        "text_title": "#F8FAFC",
        "text_muted": "#94A3B8",
        "accent": "#F59E0B",
        "accent_hover": "#D97706",
        "accent_text": "#111827",
        "btn_secondary": "#334155",
        "danger_bg": "#3B1D24",
        "danger_hover": "#5A2632",
        "danger_text": "#FCA5A5",
        "chart_bg": "#1E2230",
        "chart_tick": "#CBD5E1",
    },
    "light": {
        "mode": "light",
        "bg_app": "#F1F5F9",
        "bg_sidebar": "#E2E8F0",
        "bg_card": "#FFFFFF",
        "bg_surface": "#F8FAFC",
        "hover_nav": "#CBD5E1",
        "text_main": "#1E293B",
        "text_title": "#0F172A",
        "text_muted": "#475569",
        "accent": "#D97706",
        "accent_hover": "#B45309",
        "accent_text": "#FFFFFF",
        "btn_secondary": "#CBD5E1",
        "danger_bg": "#FEE2E2",
        "danger_hover": "#FECACA",
        "danger_text": "#991B1B",
        "chart_bg": "#FFFFFF",
        "chart_tick": "#334155",
    },
}


def obter_tema_atual() -> str:
    try:
        valor = TEMA_FILE.read_text(encoding="utf-8").strip().lower()
        if valor in PALETAS:
            return valor
    except OSError:
        pass
    return "dark"


def guardar_tema(tema: str) -> None:
    modo = tema if tema in PALETAS else "dark"
    TEMA_FILE.parent.mkdir(parents=True, exist_ok=True)
    TEMA_FILE.write_text(modo, encoding="utf-8")
    ctk.set_appearance_mode(PALETAS[modo]["mode"])


def cores_tema(tema: str | None = None) -> dict[str, str]:
    modo = tema if tema in PALETAS else obter_tema_atual()
    return PALETAS[modo]