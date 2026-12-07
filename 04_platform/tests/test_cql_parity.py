import re

from ffrdi.interop import triage_plandefinition
from ffrdi.interop.conformance import CQL_PATH, HOST_EVALUATED, cql_library
from ffrdi.triage.catalog import RED_FLAGS

CQL = CQL_PATH.read_text(encoding="utf-8")
DEFINES = set(re.findall(r'^define "([^"]+)"', CQL, re.M))


def test_every_reason_code_is_in_cql_or_host_evaluated():
    for code in RED_FLAGS:
        assert (code in DEFINES) != (code in HOST_EVALUATED), code


def test_plandefinition_cql_identifiers_resolve():
    pd = triage_plandefinition()
    assert pd["library"] == [cql_library()["url"]]
    for a in pd["action"]:
        e = a["condition"][0]["expression"]
        if e["language"] == "text/cql-identifier":
            assert e["expression"] in DEFINES


def test_cql_syndrome_values_match_python_enum():
    from ffrdi.domain import Syndrome
    assert {s.value for s in Syndrome} == set(re.findall(r"(?:then|else) '([A-Z_]+)'", CQL.split('define "Syndrome"')[1].split("end")[0]))
