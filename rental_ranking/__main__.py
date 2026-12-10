import os

# Keep the single-threaded LightGBM path deterministic before numeric libraries start.
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

from rental_ranking.pipeline import main

if __name__ == "__main__":
    raise SystemExit(main())
