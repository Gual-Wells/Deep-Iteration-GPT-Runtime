# ChatGPT local personalization

This directory preserves the root 5.0.0-alpha.5 thin-router files for frozen legacy use. For the current Chat L1.4 use [codex/CHAT.md](../codex/CHAT.md) and `tools/codex.py chat export --pin VERSION@SHA --out NEW_DIRECTORY`. Do not combine the legacy root-stable router with the new fixed-version Chat protocol. These historical text files retain their bytes.

Use `CHATGPT_LOCAL_PERSONALIZATION.txt` as the primary compact router. `CHATGPT_LOCAL_PERSONALIZATION_FREE_GO.txt` is byte-identical for clients with smaller personalization surfaces. `CHATGPT_LOCAL_PERSONALIZATION_FULL.txt` explains the same router/transport contract in expanded form.

These files deliberately remain thin. Alpha 5 adds no versioned execution semantics locally. The local layer only enforces candidate routing, an actual repository acquisition attempt, admissible mutable-ref provenance, transport-specific connector/REST resolution, immutable SHA pinning, staged authority handoff and failure evidence. All invocation/parameter/time/N/S/R/D/L/stop/proof semantics still live only in the pinned repository protocol.
