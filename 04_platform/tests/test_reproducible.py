import json
from pathlib import Path

from ffrdi.dataset import SyntheticCaseGenerator

SAMPLE = Path(__file__).resolve().parents[2] / "03_standard" / "synthetic_sample_50.json"


def test_seeded_generation_reproduces_published_sample():
    """Characterisation test: seed 2026 regenerates the published 50-record sample exactly."""
    regenerated = SyntheticCaseGenerator(seed=2026).generate(1500)[:50]
    assert regenerated == json.loads(SAMPLE.read_text(encoding="utf-8"))
