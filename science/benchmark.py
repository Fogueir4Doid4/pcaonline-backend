"""CPU do ajuste e pico RSS absoluto, em um processo Linux novo para cada matriz."""
import argparse
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time


SHAPES = [(12, 5), (40, 30), (175, 401), (316, 316), (100, 1000), (100, 1001)]


def measure(rows, cols):
    import numpy as np
    from .pca import fit

    t0 = time.process_time_ns()
    x = np.random.default_rng(20261207).normal(size=(rows, cols))
    fixture_cpu = time.process_time_ns() - t0
    ids = [f"V{i + 1}" for i in range(cols)]
    rss_before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    start_cpu = time.process_time_ns()
    start_wall = time.perf_counter_ns()
    try:
        fit(x, 2, ids)
        result = "ajustado"
    except ValueError as error:
        result = str(error)
    return {
        "rows": rows, "columns": cols, "float64_bytes": x.nbytes, "outcome": result,
        "fixture_cpu_ms": round(fixture_cpu / 1e6, 3),
        "fit_cpu_ms": round((time.process_time_ns() - start_cpu) / 1e6, 3),
        "fit_wall_ms": round((time.perf_counter_ns() - start_wall) / 1e6, 3),
        "rss_before_kib": rss_before,
        "rss_peak_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shape", type=int, nargs=2, help=argparse.SUPPRESS)
    parser.add_argument("--repetitions", type=int, default=5)
    args = parser.parse_args()
    if args.shape:
        print(json.dumps(measure(*args.shape), ensure_ascii=False))
        return
    if args.repetitions < 1:
        parser.error("--repetitions deve ser positivo")
    import numpy as np
    from threadpoolctl import threadpool_info

    env = {**os.environ, "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}
    report = {"python": sys.version.split()[0], "numpy": np.__version__, "system": os.uname().sysname,
              "machine": os.uname().machine, "blas": [lib["internal_api"] for lib in threadpool_info()],
              "seed": 20261207, "pc": 2, "threads": 1, "runs": []}
    for rows, cols in SHAPES:
        for _ in range(args.repetitions):
            run = subprocess.check_output(
                [sys.executable, "-m", "science.benchmark", "--shape", str(rows), str(cols)],
                cwd=Path(__file__).resolve().parents[1], env=env, text=True)
            report["runs"].append(json.loads(run))
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
