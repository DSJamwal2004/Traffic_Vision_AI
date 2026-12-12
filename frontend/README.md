# Traffic Vision AI - Frontend

The frontend for Traffic Vision AI, built with React 19, TypeScript, Vite, MapLibre GL JS, and Tailwind CSS.

## Prerequisites
- Node.js 20.19+ or 22 (required by Vite 8; CI uses Node 22)
- npm (v9 or higher)
- The Traffic Vision AI Backend (running locally or deployed)

## Installation

1. Install dependencies:
   ```bash
   npm install
   ```

2. Environment Variables:
   Copy `.env.example` to `.env` and configure your settings:
   ```bash
   cp .env.example .env
   ```
   **Variables** (see `.env.example` for details):
   - `VITE_API_BASE_URL`: origin of the backend API, without `/api/v1` (e.g. `https://your-backend.example.com`).
     - **Local development:** leave it empty. The app calls relative `/api/v1/...` URLs and the Vite dev server proxies them to `http://localhost:8000`.
     - **Production with a separate backend origin (e.g. Vercel + Render):** required.
   - `VITE_MAP_STYLE_URL`: URL for your MapLibre style JSON (optional; defaults to the Carto dark-matter style).

   Vite inlines `VITE_*` variables at **build time**: after changing them you must rebuild/redeploy. They end up in the public bundle, so never store secrets in them.

## Development

Run the development server with Hot Module Replacement (HMR):
```bash
npm run dev
```

The app will be available at `http://localhost:3000` (configured in `vite.config.ts`). 
Note: Ensure the backend is running to avoid API errors and failed authentication.

## Testing

Run the Vitest test suite:
```bash
npm run test
```

`npm run test` starts Vitest in watch mode; use `npm run test -- --run` for a single run (CI style). Type-check with `npx tsc -b` and lint with `npm run lint`.

## Production Build

1. Build the application for production:
   ```bash
   npm run build
   ```

2. Preview the production build locally:
   ```bash
   npm run preview
   ```

## Deployment Notes

### API base URL
All API requests go through `src/api/client.ts`, which prefixes every `/api/v1/...` path with `VITE_API_BASE_URL` (trailing slashes are normalised; query strings are preserved). When the variable is empty, requests stay relative.

**Verifying a deployment:** open the deployed site, open DevTools → Network, filter on `api/v1`, and log in. The `POST .../api/v1/auth/login` request must go to your backend origin (not the frontend's origin) and return `application/json`. If the client receives HTML or another non-JSON body it raises an `INVALID_RESPONSE` error ("Received an unexpected non-JSON response from the API") instead of treating the page as data.

### SPA Routing
Traffic Vision AI is a Single Page Application (SPA) using React Router for client-side routing.
**Crucial Deployment Step:** Your production web server (Nginx, Apache, AWS S3/CloudFront, Vercel, Netlify) must be configured to route all unknown requests to `index.html`. 

Failure to configure SPA fallback routing will result in 404 errors when users refresh the page on any route other than the root (`/`).

The included `vercel.json` applies this fallback to every path **except** `/api/...`, so a build that was deployed without `VITE_API_BASE_URL` gets a visible 404 for API calls instead of a silently returned `index.html`.

### Code Splitting
The application is aggressively code-split at the route level using `React.lazy()` and `<Suspense>`. This ensures that the initial bundle size is small and chunks for heavy modules (like the Map, Analytics, and Admin) are only loaded when required by the user.

### MapLibre GL JS
The application uses pure `maplibre-gl` for rendering the base map and GeoJSON layers. We intentionally avoid React wrapper libraries for the map (e.g. `react-map-gl`) to maximize performance and guarantee fine-grained control over WebGL context cleanup.

## Technologies Used
- **Framework**: React 19 + TypeScript
- **Bundler**: Vite
- **Routing**: React Router DOM v7
- **Styling**: Tailwind CSS + Lucide React (Icons)
- **State/Data Fetching**: TanStack Query (React Query)
- **Mapping**: MapLibre GL JS
- **Charts**: Recharts
- **Testing**: Vitest + React Testing Library
