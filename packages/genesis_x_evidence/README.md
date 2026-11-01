# Evidence engine and knowledge graph (services 1 and 9, Domain K)

- Status: **partially implemented**
- API: `/api/v1/evidence`, `/api/v1/knowledge-graph`
- Dashboard: `/evidence`, `/knowledge`

## What is here

| Piece | File | What it does |
|---|---|---|
| Claims, sources, links, maturity | `service.py`, `maturity.py` | E0 to E5 rules, promotion gates, separation of duties; `attach_analysis` turns an analysis result into evidence on a claim without duplicates |
| Claim-backed edges | `knowledge_graph.py` | mechanistic edges must cite a claim and inherit its maturity |
| Reference graph | `reference_graph.py`, workflow `knowledge.build_reference_graph` | Hetionet v1.0 (47,031 nodes, 2.25 million edges) plus the Cell Ontology, UBERON and GO hierarchies in a checksummed SQLite file; search, neighbours, degree, shortest paths |
| AGE-X in the graph | `GET /knowledge-graph/agex` | AGE-X's every-fold mouse genes mapped through MGI orthologs to Hetionet genes, with their drugs, diseases, pathways and partners |
| Discovery Lineage Graph | `lineage.py` | every dataset version, run, result, model version, evidence source and claim, with how each came from the others, derived from the records on every request; `trace` walks upstream and downstream |

## Run it

```bash
genesis-x data fetch --only hetionet,hetionet_nodes --register
genesis-x run knowledge.build_reference_graph        # about 10 seconds
```

## API

- `GET /knowledge-graph/reference/status`, `/reference/search?q=&kind=`, `/reference/nodes/{Kind::id}`
- `GET /knowledge-graph/reference/paths?source=&target=&max_length=3&include_bulk=false`: expression and GO-membership edges (1.4 million of 2.25 million) are skipped unless `include_bulk` is set, because paths through them say little about mechanism.
- `GET /knowledge-graph/agex`
- `GET /knowledge-graph/lineage`, `/knowledge-graph/lineage/{object_id}?direction=both|up|down`

## Limits

Hetionet integrates 29 resources as of 2017 and is human only. A path shows that published relationships connect two things, not that one causes the other. Planned: PrimeKG import, STRING interactions, contradiction detection across claims.
