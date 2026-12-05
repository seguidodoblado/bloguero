import os

# tests/gui solo se recoge dentro del entorno aislado que prepara test_gui.py: así un `pytest` normal
# nunca abre ventanas en el escritorio ni toca los datos del usuario.
collect_ignore = [] if os.environ.get("BLOGUERO_GUI") else ["gui"]
