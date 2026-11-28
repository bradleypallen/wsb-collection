import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from enrich import entities, evidence, extract, links, verify  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
DATA = REPO / "data.ttl"


@pytest.fixture(scope="session")
def out(tmp_path_factory):
    """Run the offline pipeline into a scratch directory, so tests never touch the repo."""
    out = tmp_path_factory.mktemp("enrich")
    for name in ("vocab.ttl", "shapes.ttl"):
        shutil.copy(REPO / name, out / name)
    (out / "bibliography").mkdir()                   # read as it is by the service, not by the pipeline
    shutil.copy(REPO / "bibliography" / "abr50.ttl", out / "bibliography" / "abr50.ttl")
    for folder, names in (("reconciliation", ["roles.csv"]),
                          ("extractions", ["llm.jsonl", "aliases.csv", "refuted.json"])):
        (out / folder).mkdir()
        for name in names:
            if (REPO / folder / name).exists():
                shutil.copy(REPO / folder / name, out / folder / name)
    entities.build(DATA, out)
    extract.run(DATA, out)
    verify.run(DATA, out)
    evidence.build(DATA, out)
    links.build(out)
    return out
