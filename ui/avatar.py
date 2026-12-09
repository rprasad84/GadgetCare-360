"""Support-bot avatar: a small friendly face drawn with inline SVG (no image files needed).

States: welcome, thinking, smiling, confused (answer not found), error.
The animation CSS lives in styles.css.
"""

_FACE = "#1d4ed8"      # deep blue (support theme)
_FACE_DARK = "#22b8cf"  # teal outline
_WHITE = "#ffffff"


def _eyes(state: str) -> str:
    if state == "error":
        return (f'<path d="M30 36 L40 46 M40 36 L30 46 M60 36 L70 46 M70 36 L60 46" '
                f'stroke="{_WHITE}" stroke-width="4" stroke-linecap="round"/>')
    if state == "confused":
        return (f'<circle cx="35" cy="41" r="5" fill="{_WHITE}"/><circle cx="65" cy="41" r="5" fill="{_WHITE}"/>'
                f'<path d="M27 30 L42 34 M73 30 L58 34" stroke="{_WHITE}" stroke-width="3" stroke-linecap="round"/>')
    if state == "thinking":
        return (f'<circle cx="38" cy="41" r="5" fill="{_WHITE}"/><circle cx="68" cy="41" r="5" fill="{_WHITE}"/>')
    return f'<circle cx="35" cy="41" r="5" fill="{_WHITE}"/><circle cx="65" cy="41" r="5" fill="{_WHITE}"/>'


def _mouth(state: str) -> str:
    if state in ("smiling", "welcome"):
        return f'<path d="M32 60 Q50 78 68 60" stroke="{_WHITE}" stroke-width="4" fill="none" stroke-linecap="round"/>'
    if state == "confused":
        return f'<path d="M34 68 Q42 60 50 68 T66 68" stroke="{_WHITE}" stroke-width="3.5" fill="none" stroke-linecap="round"/>'
    if state == "error":
        return f'<path d="M36 68 L64 68" stroke="{_WHITE}" stroke-width="4" stroke-linecap="round"/>'
    # thinking: three bouncing dots
    return ('<circle class="zana-dot d1" cx="38" cy="66" r="3.5" fill="#ffffff"/>'
            '<circle class="zana-dot d2" cx="50" cy="66" r="3.5" fill="#ffffff"/>'
            '<circle class="zana-dot d3" cx="62" cy="66" r="3.5" fill="#ffffff"/>')


def avatar_html(state: str = "welcome", size: int = 72) -> str:
    """Return the avatar as an HTML string (use with st.markdown(..., unsafe_allow_html=True))."""
    if state not in ("welcome", "thinking", "smiling", "confused", "error"):
        state = "smiling"
    wave = '<text x="78" y="22" font-size="16" class="zana-wave">👋</text>' if state == "welcome" else ""
    return (
        f'<div class="zana-avatar zana-{state}" style="width:{size}px;height:{size}px">'
        f'<svg viewBox="0 0 100 100" width="{size}" height="{size}" role="img" aria-label="Support {state}">'
        f'<circle cx="50" cy="50" r="46" fill="{_FACE}" stroke="{_FACE_DARK}" stroke-width="4"/>'
        f'<rect x="38" y="2" width="24" height="8" rx="4" fill="{_FACE_DARK}"/>'
        f'{_eyes(state)}{_mouth(state)}{wave}</svg></div>'
    )
