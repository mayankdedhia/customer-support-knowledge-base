import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

from src import config as c
from src.data_loader import fingerprint, load_docs
from src.evaluation import metrics, run_case
from src.retriever import MODES, Retriever


def main():
    path = c.ROOT / "eval"
    cases = json.loads((path / "eval_dataset.json").read_text())
    retriever = Retriever(load_docs())
    report = dict(
        date=datetime.now(UTC).isoformat(),
        model=c.MODEL,
        embedding=c.EMBED,
        threshold=c.MIN_SIM,
        corpus=fingerprint(retriever.docs),
        metrics={},
        rows=[],
    )
    (path / "results").mkdir(exist_ok=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        for mode in MODES:
            rows = list(
                pool.map(lambda case, mode=mode: run_case(case, mode, retriever), cases)
            )
            report["rows"].extend(rows)
            report["metrics"][mode] = metrics(rows)
            print(mode, report["metrics"][mode], flush=True)
    target = path / "results/latest.json"
    tmp = target.with_suffix(".tmp")
    tmp.write_text(json.dumps(report, indent=2))
    tmp.replace(target)


if __name__ == "__main__":
    main()
