# Repository checks

Run both scripts from the repository root:

```powershell
python tools/check_layers.py
python tools/trace_check.py
```

`check_layers.py` rejects imports from the model layer into the controller or view layers, imports from the controller into the view layer, and direct Flet imports from either layer.

`trace_check.py` validates the requirements matrix rows and the existence of repository paths cited in its implementation and verification columns. It does not assert that a requirement has an automated test or that the cited evidence proves behavior.
