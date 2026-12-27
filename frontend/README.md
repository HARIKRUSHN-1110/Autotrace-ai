# AutoTrace AI frontend

This folder includes all original React source files and the Step 1 Excel comparison changes. The synthetic demo runs independently. Live Excel comparison uses the separate Python backend on port 8000.

## Start in VS Code on Windows

1. Stop Vite with Ctrl+C. Rename your current frontend folder to frontend-backup to preserve edits. Extract this ZIP in a temporary location. Place the single frontend folder directly beside backend and src in your project root. Check that frontend/src/main.jsx and frontend/package.json exist. Avoid an extra frontend folder inside frontend.
2. Open a terminal in the project root. Use Node.js 22.12 or newer on the 22 line, or Node.js 24 LTS. The Python virtual environment can stay active.
3. Run these commands.

```powershell
cd frontend
node --version
npm ci
npm run dev
```

Open the Local URL printed by Vite, usually http://localhost:5173. Stop the server with Ctrl+C. On later visits only run `npm run dev` inside the frontend directory. If PowerShell blocks npm.ps1, use `npm.cmd ci` and `npm.cmd run dev` or switch to Command Prompt.

For Excel comparison, keep the existing FastAPI server running. To restart it, open a separate Command Prompt at your project root with the project virtual environment activated and run `python -m uvicorn backend.main:app --reload --reload-dir backend`. Open the URL printed by Vite. Choose Upload files, select both .xlsx workbooks under Test results, and click Compare Excel. Example workbooks are in backend/examples in the Step 1 backend package.

## First demo investigation

1. Leave baseline v1.0 and candidate v2.0 selected. You should see 12 tests, a 75% candidate pass rate, 3 regressions and 2 improvements.
2. Select the Regressions card to filter the table. Click a test ID to update the chart. The filters narrow the table, while the summary always describes all 12 tests.
3. On AEB_001, open Signal Explorer and choose AEB state. The first rising edges occur at 2.40 s and 3.20 s. The candidate activates 800 ms later in this synthetic trace. Drag to zoom and double-click to reset. CSV exports use seconds, km/h for speed, seconds for TTC and 0/1 for AEB state.
4. Open AI Investigator and ask "Which diagnostic events occurred?" The radar timeout at 3.12 s is 80 ms before candidate activation. Timing alone does not establish a cause. Only AEB_001 in v2.0 has a demo diagnostic log.
5. Choose View report and download the Markdown file. The bracketed numbers refer to demo report sections. The current report summarizes the selected fixture independently of the questions asked.

## How the components work

| Source | Responsibility |
| --- | --- |
| src/main.jsx | Mounts React into the root element and loads the font and styles. |
| src/App.jsx | Owns the selected test, release pair, filters, files and conversations. Header and Releases change the current view and release pair. |
| src/Overview.jsx | Shows totals, candidate events and test results. A row click tells App which test to select. |
| src/Signals.jsx | Renders comparisons with Plotly, manages zoom and line visibility, and exports signal samples. |
| src/Uploads.jsx | Opens a native dialog for choosing, dropping, replacing and removing files before confirming a selection. |
| src/Investigation.jsx | Displays a rule-based conversation and the downloadable demo report. |
| src/api.js | Sends the two Excel files to FastAPI via the Vite development proxy. |
| src/ExcelComparison.jsx | Shows matched and unmatched test IDs and verdict changes from the server. |
| src/demo.js | Supplies synthetic verdicts, generated samples, events and canned answers. These fixtures are isolated from selected files. |
| src/styles.css | Combines custom visual styles with Tailwind utilities for layout, spacing and responsive behavior. |

### Why these React features are useful

- `useState` remembers values as the screen updates. When you select AEB_003, App updates the selected ID and passes the corresponding row to the chart and timeline through component inputs called props.
- `useMemo` keeps the same comparison rows while you type in the search bar. Plotly can keep its zoom because the selected row object stays the same until you change releases or tests.
- `useRef` gives Plotly the actual chart element. `useEffect` draws the chart after React mounts the element and removes the chart and resize observer when the view changes.
- The thread key combines baseline, candidate and test ID. This prevents a conversation about one comparison from appearing in another. All conversations and file selections clear on refresh.

## File selection and scope

Compare Excel sends the two selected workbooks to the local backend. Keep locally in demo retains selected files in browser memory only. Other file types stay in the tab in this version. Return to demo restores the synthetic dashboard. The demo uses synthetic traces and rule-based answers. Selection and conversations clear on refresh.

## Check the frontend

Run `npm test` for three focused checks and `npm run build` for a production build. Use `npm run preview` to serve that build locally. Vite may flag the Plotly bundle size. It loads separately from the main interface. No hosting or cloud configuration is included.
