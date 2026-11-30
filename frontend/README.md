# v0.5 control integration

The built frontend connects to real steady/dynamic MESH, sampled PID and local MPC.
From the repository root run `.venv/bin/python -m uvicorn distilltwin.api:app --host
127.0.0.1 --port 8002`. Open http://127.0.0.1:8002 . Initialize dynamics, configure
Process Control, and start. AI energy optimization is disabled. See
../docs/CONTROL_MODEL.md and ../docs/CONTROL_REPORT_FA.md.

The notes below describe the original frontend foundation and development setup.

# DistillTwin engineering dashboard

React + TypeScript + Vite + Tailwind + React Three Fiber/Drei + Three.js +
Plotly + Zustand + Lucide + React Hook Form + Zod.
This frontend lives alongside the existing Phase 1 Python property engine.
The engine, its tests and reference configuration are unchanged.

## Ready-built preview, no Node install required
From the parent project:
```bash
python3 -m http.server 5186 --bind 127.0.0.1 --directory frontend/dist
```
Open http://127.0.0.1:5186 and keep Terminal running.
Do not open dist/index.html using file://; module loading needs HTTP.
This static preview has no API proxy. Backend features remain disconnected.

## Development (Node 22+ recommended)
```bash
cd frontend
npm install
npm run dev -- --port 5186
```
Or reproduce the exact dependency resolution with pnpm 12.18.0:
```bash
pnpm install --frozen-lockfile
pnpm dev -- --port 5186
```
pnpm-lock.yaml records the dependency versions used here. npm install resolves
package.json ranges, so it is convenient but not the exact locked installation.

## Checks and production build
```bash
npm test
npm run build
npm run preview -- --port 5186
```
The build runs strict TypeScript checking first. Tests use Vitest/jsdom.
3D and Plotly are lazy-loaded; device pixel ratio is capped at 1.5.
On-demand WebGL rendering runs unless illustrative flow animation is enabled.
Bundled local font data avoid an external font/CDN dependency.

## Existing API
Development proxy forwards /health and /api to http://127.0.0.1:8002.
The existing FastAPI service supports health and equilibrium properties only.
A healthy response does NOT enable a column solver. The Connect button reports
property-only service status when /api/capabilities is missing.

Future contracts and endpoints are documented in API_CONTRACT.md.
Set VITE_API_BASE_URL before building for a separately hosted API. Configure
backend CORS for the frontend origin; no API secrets belong in VITE_* variables.

## Functional UI
Ten sidebar workspaces; responsive navigation; selection of all twenty trays;
orbit/zoom/pan and camera reset; translucent/opaque shell; tray labels; illustrative
pipe motion; data-driven temperature/composition coloring; saved session-local
operating drafts; form validation; snapshot/CSV/configuration export gates;
controller and disturbance draft interfaces; optimization constraint interface;
live diagnostics renderer; synchronized Plotly time charts and image export.

Configurations are held in browser memory, not persisted across reloads. Export
a configuration JSON to preserve it. Controller/optimization drafts are local
editing interfaces and reset when their workspace is unmounted.
No artificial engineering demonstration values are shipped.

## Awaiting computational models
Steady-state MESH, dynamic column simulation, PID, MPC, optimization and benchmark
services are not implemented. Their execution actions stay disabled.
The command adapter is a proposed contract, not a tested live simulation service.
Every displayed state value must pass the backend snapshot schema.
Property-only Phase 1 examples are not substituted for column stage values.

