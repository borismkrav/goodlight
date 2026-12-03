# Frontend

React app for plans. Page URLs such as `/plans` stay on Vite. API calls use `/api`, and Vite forwards that prefix to the FastAPI server on port 8000.

```bash
npm install
npm run dev
```

Open http://localhost:5173. Start the API first with `uv run uvicorn backend.main:app --reload` from the repository root.

Tests and lint:

```bash
npm test
npm run lint
```

`npm test` runs the Vitest tests once. `npm run lint` runs oxlint, then `scripts/checkDesignScales.mjs`, which fails on a class or value outside the design scales.
