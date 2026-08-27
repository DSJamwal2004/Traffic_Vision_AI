# Traffic Vision AI - Frontend

The frontend for Traffic Vision AI, built with React 19, TypeScript, Vite, MapLibre GL JS, and Tailwind CSS.

## Prerequisites
- Node.js (v18 or higher recommended)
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
   **Required Variables:**
   - `VITE_API_BASE_URL`: URL of the backend API (default: `http://localhost:8000`)
   - `VITE_MAP_STYLE_URL`: URL for your MapLibre style JSON (e.g., from MapTiler, Protomaps, Carto).

## Development

Run the development server with Hot Module Replacement (HMR):
```bash
npm run dev
```

The app will be available at `http://localhost:5173`. 
Note: Ensure the backend is running to avoid API errors and failed authentication.

## Testing

Run the Vitest test suite:
```bash
npm run test
```

For continuous testing (watch mode):
```bash
npm run test:watch
```

To view UI coverage of the tests, use:
```bash
npm run coverage
```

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

### SPA Routing
Traffic Vision AI is a Single Page Application (SPA) using React Router for client-side routing.
**Crucial Deployment Step:** Your production web server (Nginx, Apache, AWS S3/CloudFront, Vercel, Netlify) must be configured to route all unknown requests to `index.html`. 

Failure to configure SPA fallback routing will result in 404 errors when users refresh the page on any route other than the root (`/`).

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
