# macOS execution

Open Terminal in the extracted `distilltwin-phase1` folder. Python3.11+ and Node20+
are required for rebuilding (the package also includes the production frontend).

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev,api,solver]'
python -m pytest tests -q
cd frontend
npx pnpm@10 install --frozen-lockfile
npx pnpm@10 build
cd ..
python -m uvicorn distilltwin.api:app --host 127.0.0.1 --port 8002
```

Keep this Terminal open and visit http://127.0.0.1:8002 . Select Energy Optimization.
Save operating assumptions first; configure bounds containing that baseline; run
Optimize My Column. Results persist only while this backend process is running.
This is a local URL, not a public deployment.

Reproducible studies, in a second Terminal with the same venv activated:

```sh
python scripts/optimization_studies.py
python scripts/optimization_assessments.py
```

Results are written to `reports/optimization/`. Study comparisons use identical
feed, pressure, model, seed42 and a48-evaluation search budget. Additional mandatory
verification costs are reported separately. Numerical termination is not a global
optimum certificate. Do not compare algorithms by savings alone.
