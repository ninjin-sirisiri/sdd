# Replay: HTML への CSS の埋め込み

- Current spec: `docs/sdd/specs/2026-12-31-html-embedded-css-design.md`
- Replaced specs: none
- Copy: `tests/replay/embedded_css.qnt`
- Driver: `tests/replay/replay_embedded_css.py`
- Command: `python3 scripts/quint-spec replay -- <venv>/bin/python -m pytest -q --quint-fresh tests/replay/replay_embedded_css.py`, from the repository root. `<venv>` is a virtual environment outside the repository with `tests/replay/requirements.txt` installed
- Versions: Quint 0.35.1, pytest-quint-connect 1.12.0
- Tried: 100 sequences of up to 20 steps, seed 1
- Not compared: none
- Without this pack: `npm install --prefix ~/quint @informalsystems/quint@0.35.1`, then run the pytest part of the command with `QUINT=~/quint/node_modules/.bin/quint` and `QUINT_BACKEND=typescript`

| Rule | Replayed | Broken on purpose | Other verification |
|---|---|---|---|
| `AC-05` a digest is given only to a current body | yes | noticed at `refuseFinish` | |
| `AC-07` restyling keeps a stale page stale | yes | noticed at `restyle` | |
| `AC-12` a committed page matches its Markdown | yes | noticed at `editMarkdown` | |
| `AC-10` changed text is never committed alone | yes | noticed at `workerSave` | |
| `AC-09` older CSS does not stop a commit | yes | noticed at `commitStyleOnly` | |
| `AC-13` the working AI writes no HTML with auto authoring | yes | noticed at `workerSave` | |

- Exceptions: none
- The `claude` executable is a stand-in, so no model is called, and the waits of the HTML worker are shorter. The commands, the hooks, and `git commit` are the real ones.
- After `editMarkdown`, the driver tries the commit with the pre-commit check only. The Claude Code hook would first create the HTML, which is a step of its own.
