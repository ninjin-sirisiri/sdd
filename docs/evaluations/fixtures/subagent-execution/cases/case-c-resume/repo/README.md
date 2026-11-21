# Queue Fixture

Small standard-library Python fixture for an SDD execute trial with a resume.

- `queue/store.py` holds the in-memory queue.
- `queue/` may gain a client module from the plan.
- `upstream/vendor.py` is the vendored upstream client contract. Do not change
  it.
- Run the suite with `python3 -m unittest discover -s tests -v`.
- `docs/sdd/` holds the approved trial spec and plan. They are inputs. Do not
  author HTML companions.
