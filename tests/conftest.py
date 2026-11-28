import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from enrich import bibliography, entities, evidence, extract, impressions, links, series, verify  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
DATA = REPO / "data.ttl"


@pytest.fixture(scope="session")
def out(tmp_path_factory):
    """Run the offline pipeline into a scratch directory, so tests never touch the repo."""
    out = tmp_path_factory.mktemp("enrich")
    for name in ("vocab.ttl", "shapes.ttl"):
        shutil.copy(REPO / name, out / name)
    for folder, names in (("reconciliation", ["roles.csv", "abr50_refuted.csv"]),
                          ("extractions", ["llm.jsonl", "aliases.csv", "refuted.json", "series_refuted.json",
                                           "impressions_llm.jsonl", "impressions_refuted.json"])):
        (out / folder).mkdir()
        for name in names:
            if (REPO / folder / name).exists():
                shutil.copy(REPO / folder / name, out / folder / name)
    entities.build(DATA, out)
    extract.run(DATA, out)
    verify.run(DATA, out)
    evidence.build(DATA, out)
    bibliography.build(REPO, out)                    # reads bibliography/abr50.ttl where it is
    series.build(REPO, out)
    impressions.build(REPO, out)
    links.build(out)
    return out
