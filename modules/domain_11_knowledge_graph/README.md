# Domain 11: Knowledge graphs and scientific intelligence (Discovery Lineage Graph)

## Status

- Implementation: **partially implemented** (module version 1.0)
- Validation: **evaluated on real data, exploratory**
- API: `/api/v1/knowledge-graph`
- Dashboard: `/knowledge`
- Source: `modules/domain_11_knowledge_graph`, `packages/genesis_x_knowledge_graph`
- Manifest: `module.yaml`, configuration: `config.yaml`

## What it does

Knowledge graphs at two levels. Claim-backed edges between biological entities inherit the evidence maturity of the claim behind them. The reference graph imports Hetionet v1.0 (47,031 nodes, 2.25 million edges) with the Cell Ontology, UBERON and GO hierarchies into a checksummed SQLite file, and answers search, neighbour and shortest-path queries. AGE-X's every-fold genes are mapped into it through MGI orthologs. The Discovery Lineage Graph links every dataset version, run, result, model version, evidence source and claim to what it came from. The machinery is the shared package `genesis_x_knowledge_graph`; this folder holds the domain workflow and module files.

A path shows that published relationships connect two things, not that one causes the other. Expression and GO-membership edges (1.4 million of 2.25 million) are skipped in path queries unless `include_bulk=true`, because paths through them say little about mechanism.

## Run it

```bash
genesis-x data fetch --only hetionet,hetionet_nodes --register
genesis-x run knowledge.build_reference_graph        # about 10 seconds
```

## Workflows

- `knowledge.build_reference_graph`

## Data schemas

Result files are validated against these in the tests:

- `schemas.py`: ReferenceGraphSummary

## Configuration

Defaults are in `config.yaml`; override any per run with `--param key=value` (CLI) or `parameters` (API). The run records the values it used.

## Example

```bash
python modules/domain_11_knowledge_graph/examples/example_workflow.py
```

Runs in a throwaway sandbox on clearly labelled synthetic or miniature data and prints what it found.

## Tests

- `modules/domain_11_knowledge_graph/tests`
- `tests/unit/test_evidence.py`

## Validation

| Acceptance criterion | Result | Evidence |
|---|---|---|
| Parses Hetionet TSV and SIF and OBO ontologies | passed | `modules/domain_11_knowledge_graph/tests/test_knowledge_graph.py` |
| Path queries return the known connection in a fixture graph | passed | `modules/domain_11_knowledge_graph/tests/test_knowledge_graph.py` |
| Builds from the full Hetionet (2.25 million edges) and maps 30 of 37 AGE-X genes | passed | `modules/domain_11_knowledge_graph/README.md` |

## Dependencies

- hetionet, hetionet_nodes: registered (in the cloud copy; run genesis-x data fetch hetionet,hetionet_nodes on the owner's machine)
- cell_ontology, uberon, gene_ontology: registered
- PrimeKG, STRING (tier 2): missing

## Known limitations

- Hetionet dates from 2017; newer findings are missing.
- 7 of 37 AGE-X genes have no human ortholog in Hetionet.

## Gaps

- PrimeKG and STRING imports
- publication and clinical-trial graphs
- contradiction detection across claims
- temporal evidence tracking
