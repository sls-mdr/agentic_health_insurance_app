"""Card, bubble and TECHNIK styles (design 2026-11-17, look "Weiche Karten").

Only our own container keys are styled (Streamlit renders `key="tech-rag-0"` as the class
`st-key-tech-rag-0`), never Streamlit's internal class names, so updates do not break it.
Colors and font come from .streamlit/config.toml; the extra colors are below.
"""

import streamlit as st

STYLES = """
[class*="st-key-answer-"] {
  background: #ffffff;
  border-radius: 14px;
  padding: 16px 18px;
  box-shadow: 0 2px 10px rgba(28, 40, 56, .06);
}
[class*="st-key-user-"] {
  background: #2f6fde;
  border-radius: 12px;
  padding: 10px 14px;
  width: fit-content;
  max-width: 100%;
}
[class*="st-key-user-"] * { color: #ffffff; }

/* technical details for the course: dark grey box marked TECHNIK */
[class*="st-key-tech-"] {
  position: relative;
  background: #2b3036;
  color: #e6e9ed;
  border-radius: 8px;
  padding: 30px 12px 10px;
}
[class*="st-key-tech-"]::before {
  content: "TECHNIK";
  position: absolute;
  top: 8px;
  right: 10px;
  padding: 3px 6px;
  border-radius: 4px;
  background: #9aa3ad;
  color: #2b3036;
  font: 600 10.5px/1 ui-monospace, "SFMono-Regular", Menlo, monospace;
  letter-spacing: .08em;
}
/* Light text on the dark box. Spans are left out so status icons keep their green/red,
   and alert boxes (st.error inside the live status) keep their own text color. */
[class*="st-key-tech-"] :is(p, summary, label, li, div):not([role="alert"]):not([role="alert"] *) {
  color: #e6e9ed;
}
[class*="st-key-tech-"] small,
[class*="st-key-tech-"] em { color: #9aa3ad; }
[class*="st-key-tech-"] a { color: #9ec1ff; }
[class*="st-key-tech-"] details {
  background: transparent;
  border-color: #3d434b;
}
[class*="st-key-tech-"] hr { border-color: #3d434b; }
"""


# Hides every TECHNIK box at once (sidebar switch "Technik anzeigen").
HIDE_TECH = """
[class*="st-key-tech-"] { display: none !important; }
"""


def inject_styles(show_tech: bool = True) -> None:
    st.html(f"<style>{STYLES}{'' if show_tech else HIDE_TECH}</style>")
