# Frontend (React + shadcn/ui)

The review UI for the SAR drafting assistant. It talks to the FastAPI backend under `/api`.

```bash
npm install
npm run dev     # http://localhost:5173, proxies /api to http://127.0.0.1:8000 (start scripts/serve.py first)
npm run build   # writes ../backend/sar_assistant/static/dist, served by scripts/serve.py
```

The built files are committed, so running the app does not require Node. Rebuild after changing anything in `src/`.
