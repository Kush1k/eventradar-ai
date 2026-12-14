# EventRadar AI frontend

This React/Vite application uses the FastAPI backend in `../backend`.

For local setup, API-key configuration, discovery sources and deployment instructions, see the [project README](../README.md).

Run the app from this directory:

```powershell
npm install
npm run dev
```

During local development, Vite forwards `/api` requests to `http://127.0.0.1:8000`. For Vercel, set `VITE_API_URL` to the backend URL ending in `/api`.
