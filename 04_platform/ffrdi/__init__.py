"""FF-RDI — reference implementation of the Triage-TiTrATE-XAI ecosystem (NRIIS 4865430).

Layers: domain -> dataset (OVD-CDM) -> triage (rules) -> features -> models -> xai
        -> evaluation -> interop (FHIR) -> platform (routing, pipeline, audit) -> api.
"""

__version__ = "0.3.0"
OVD_SCHEMA_VERSION = "0.1.0"
