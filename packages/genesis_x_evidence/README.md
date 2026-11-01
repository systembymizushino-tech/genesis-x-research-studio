# Evidence engine (shared service 1)

- Status: **partially implemented**
- API: `/api/v1/evidence`; dashboard: `/evidence`

| Piece | File | What it does |
|---|---|---|
| Claims, sources, links | `service.py` | claims start at E0 as proposals; sources carry an independence group; `attach_analysis` turns an analysis result into evidence on a claim without duplicates |
| Maturity | `maturity.py` | the E0-E5 rules (cumulative), promotion gates with separation of duties; a computational result is never promoted automatically |

The knowledge graphs built on claims and reference data (claim-backed edges, the Hetionet reference graph, the Discovery Lineage Graph) are in `packages/genesis_x_knowledge_graph`, served by Domain 11 (`modules/domain_11_knowledge_graph`).

## Known limitations

Contradiction detection across claims and a living evidence review (with Domain 13) are not built.
