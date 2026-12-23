# Drošais starts: ja uz Pico ir fails "nostart", programma nestartē (izstrādei).
import os
if "nostart" not in os.listdir():
    import kospel
