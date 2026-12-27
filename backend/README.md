# AutoTrace AI · FastAPI step 1

This update adds Excel verdict comparison to the React project. It uses your existing Python classes and regression logic. Keep the existing Python project and React frontend.

## Install on your Windows machine

Stop Vite with Ctrl+C. Extract the update somewhere temporary, then merge its two folders into the AutoTraceAI project root beside pyproject.toml. The backend folder is new. The frontend folder is a partial update. Keep the rest of the frontend, including package.json and node_modules.

Back up any local edits before replacing these three files.

- frontend/src/App.jsx
- frontend/src/Uploads.jsx
- frontend/vite.config.js

The other two frontend files, src/ExcelComparison.jsx and src/api.js, are new. No frontend packages were added. The original standalone HTML preview remains offline.

### Terminal 1 · Python

In VS Code, choose Command Prompt as the terminal profile. Start from any folder with the following commands. Skip the activation line if the correct virtual environment is already active.

```cmd
cd /d C:\Users\Dell\VENVs\AutotraceAI
.venv\Scripts\activate.bat
python -m pip install -r backend\requirements.txt
python -m backend.check
python -m uvicorn backend.main:app --reload --reload-dir backend
```

The check calls the Python comparison handler on the included workbooks. It expects "Excel comparison passed: 5 matched, 1 added, 1 removed." Keep the example files unchanged for this check.

If the autotraceai module is missing, verify your Python interpreter and run `python -m pip install -e .` from the directory containing pyproject.toml. This update assumes the existing imports in backend/main.py and the compare_releases signature from the earlier project. A module or function that was renamed locally needs its import or call updated there.

Leave the server running. Check http://127.0.0.1:8000/api/health for comparison_ready set to true. Use http://127.0.0.1:8000/docs to inspect the two routes and try Excel uploads directly. The root URL has no dashboard route.

### Terminal 2 · React

Open another Command Prompt terminal in VS Code.

```cmd
cd /d C:\Users\Dell\VENVs\AutotraceAI\frontend
npm run dev
```

Open the Local URL printed by Vite. Choose Upload files, then put backend/examples/baseline.xlsx in Baseline → Test results and backend/examples/candidate.xlsx in Candidate → Test results. Choose Compare Excel. Return to demo brings back the original synthetic dashboard.

## What happens

| Service | Purpose |
| --- | --- |
| GET /api/health | Checks the server and Python imports without uploading data. |
| POST /api/releases/compare | Accepts two files, validates the worksheets and calls compare_releases. Returns matched verdicts and IDs unique to each version as JSON. |

- FastAPI registers each decorated function as an HTTP endpoint. Uvicorn runs the server. With --reload, saving Python changes restarts the server during development.
- The Vite proxy forwards /api calls to port 8000, keeping browser requests on the same origin during local development.
- FormData puts the workbooks into one request with the keys baseline_results and candidate_results. UploadFile gives Python a file-like object, so openpyxl can read the workbook without a permanent upload directory.
- TestResult and TestVerdict turn spreadsheet values into the types already used in your project. The existing compare_releases function decides how to classify a matched pair. No LLM is involved.
- The React results view hides the synthetic signals and AI answers during a real comparison. Closing or refreshing the tab clears the selection. Only local development is configured.

## Workbook format

Use one unencrypted .xlsx workbook per version. The reader chooses the test_results tab if present, otherwise the first worksheet. Put the following field names in row 1 within the first 64 columns, each exactly once. Column order can vary.

| test_id | scenario_id | software_version | configuration_id | verdict |
| --- | --- | --- | --- | --- |
| AEB_001 | Stationary vehicle ahead | v1.0 | config_A | PASS |

Use plain values, one row per test ID and one version per file. Keep identifiers as text to preserve leading zeroes. Valid verdicts are PASS, FAIL, ERROR and NOT_EXECUTED. Each file has a 5 MiB workbook limit, 32 MiB expanded content limit and 10,000 data-row limit for this local prototype. Use only trusted files. The size check runs after multipart processing. There is no public deployment, authentication or persistent storage in this step.

## Example results

| ID | Expected result | Why |
| --- | --- | --- |
| AEB_001 | Regression | PASS → FAIL |
| AEB_002 | Unchanged | PASS → PASS |
| AEB_003 | Improvement | FAIL → PASS |
| AEB_004 | Inconclusive | Candidate ERROR |
| AEB_005 | Not comparable | Configuration changed |
| AEB_006 | Baseline only | Missing from candidate |
| AEB_007 | Candidate only | New test |

Only five IDs occur in both workbooks. The summary counts verdict changes on matched IDs. This is post-execution analysis of recorded verdicts. Raw signals, diagnostic correlation, document retrieval, AI and hosting are separate steps.
