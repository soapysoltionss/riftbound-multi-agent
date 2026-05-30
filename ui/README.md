# Riftbound UI

This is a minimal Vite + React UI that posts prompts to the FastAPI backend at `/api/v1/agent/predict`.

Run locally:

```bash
cd ui
npm install
npm run dev
```

The development server proxies `/api` to `http://localhost:8000` as configured in `vite.config.ts`.
