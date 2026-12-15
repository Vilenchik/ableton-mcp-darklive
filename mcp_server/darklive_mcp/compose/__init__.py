"""Composition helpers: Euclidean rhythms, Pärt / Reich /
Glass processes, neo-Riemannian harmony, theory checks, harmonization, counterpoint, motifs.

Pure Python, no Live access: every function takes note dicts
``{pitch, start_time, duration, velocity, mute}`` and returns plain dicts (or ``{"error",
"code"}``). ``tools/compose.py`` reads clips through the bridge and writes the results back.
"""
