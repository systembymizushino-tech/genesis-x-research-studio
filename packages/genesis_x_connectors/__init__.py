"""Adapters to external scientific services and files, kept apart from the domains that use them (rule 14).

- ``http``: public-file transport (listings, resumable checksummed downloads, content checks).

Further adapters (Europe PMC, ClinicalTrials.gov, ChEMBL, AlphaFold, BioModels, an LLM provider) are added
with the domains that need them. An adapter whose service is unreachable or unconfigured reports that
plainly; it never returns invented data.
"""
