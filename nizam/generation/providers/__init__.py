"""Provider adapters (docs/05 §5; ADR-2). Vendor and engine imports live here and nowhere else (.importlinter,
provider-port). G0 holds the two that need no model: scripted replies for tests, and replay of stored completions.
The self-hosted D-187 model's adapter is added when its serving engine is chosen."""
