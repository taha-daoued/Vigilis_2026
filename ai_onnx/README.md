# ai_onnx : second pipeline (ONNX Runtime), pour comparer avec ai/ (PyTorch)
- `venv/` : environnement séparé (non versionné), mêmes versions que `ai/venv` plus onnx, onnxruntime, onnxscript. `ai_freeze_reference.txt` = versions de `ai/venv` avant l'étape 4.
- `evaluation/export_onnx.py` : export, parité et latence. Importe `vigilis_ai` depuis `ai/` (pas de copie de code).
- `models/*.onnx` : générés, hors git. Résultats : `reports/data/onnx_parity_latency.json` et `docs/EVALUATION_VIOLENCE.md`.
