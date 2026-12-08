# Aider: check the /models listing it caches

- Upstream: `Aider-AI/aider`, tip `5dc9490` (main).
- Deliverable: `models-metadata.patch`.
- Integration point: `OpenRouterModelManager._ensure_content` in `aider/openrouter.py`, after the
  listing is loaded from cache or fetched.
- Behavior: `aider/models_metadata.py` checks only each item's `describedby` extension and prints
  deduplicated warning lines (capped). It never raises and never drops an item. A listing without
  `describedby` prints nothing.
- Verification: the module was exercised in a stub package: a native listing and a clean descriptor
  warn nothing, an unknown key prints one line, and duplicate items print one line.
  `git apply --check --reverse` passes. `tests/test_models_metadata.py` was not run because the
  aider package's dependencies are not installed in this checkout.

- Draft PR: https://github.com/Aider-AI/aider/pull/6081
