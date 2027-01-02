import json
import math
import shutil
import os
from pathlib import Path
from threading import Lock
from typing import Literal
from uuid import UUID, uuid4
from fastapi import File, Form, HTTPException, UploadFile
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, Field
from pypdf import PdfReader
from dotenv import load_dotenv, dotenv_values
from .main import app, compare_workbooks
from .measurements import load_measurement
from autotraceai.analysis.metrics import extract_aeb_metrics
from autotraceai.analysis.diagnostics import load_diagnostic_events, correlate_aeb_diagnostics
import re
import unicodedata
import secrets
from fastapi import Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from tempfile import TemporaryDirectory

from autotraceai.measurement.dataset import discover_channels, load_mapped_measurement
from functools import lru_cache
from tempfile import mkdtemp


# Middleware checks requests before they reach engineering or AI functions
DEMO_TOKEN = os.getenv("AUTOTRACE_DEMO_TOKEN", "").strip()

if os.getenv("RAILWAY_ENVIRONMENT_ID") and len(DEMO_TOKEN) < 32:
    raise RuntimeError("A secure AUTOTRACE_DEMO_TOKEN is required.")

@app.middleware("http")
async def protect_demo_access(request: Request, call_next):

    if (
        request.method == "OPTIONS"
        or request.url.path == "/api/health"
        or not DEMO_TOKEN
    ):
        return await call_next(request)

    supplied_token = request.headers.get("X-AutoTrace-Token", "")

    if not secrets.compare_digest(
        supplied_token.encode("utf-8"),
        DEMO_TOKEN.encode("utf-8"),
    ):
        return JSONResponse(
            status_code=401,
            content={"detail": "Invalid or missing access code."},
        )

    return await call_next(request)


@app.get("/api/access")
def verify_demo_access():
    return {"authorized": True}


# CORS configuration
#  because frontend and backend have different web addresses. CORS allows the approved frontend to communicate with FastAPI
allowed_origins = [
    origin.strip()
    for origin in os.getenv(
        "AUTOTRACE_ALLOWED_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 1. Application configuration
# because in railway backend service we need this /data/runs
ROOT = Path(
    os.getenv(
        "AUTOTRACE_RUNS_DIR",
        str(Path.home() / ".autotraceai" / "runs"),
    )
)

ROOT.mkdir(parents=True, exist_ok=True)
LOCK = Lock()


# 2. JSON serialization utilities
def clean(obj):

    if isinstance(obj, dict):
        return {
            key: clean(value)
            for key, value in obj.items()
        }

    if isinstance(obj, (tuple, list)):
        return [clean(value) for value in obj]

    if isinstance(obj, bytes):
        return obj.decode("utf8", errors="replace")

    if hasattr(obj, "item"):
        return clean(obj.item())

    if isinstance(obj, float) and not math.isfinite(obj):
        return None

    return obj


def write(path, data):

    temporary_path = path.with_suffix(".tmp")

    temporary_path.write_text(
        json.dumps(
            clean(jsonable_encoder(data)),
            allow_nan=False,
        ),
        encoding="utf8",
    )

    temporary_path.replace(path)


def read(run_id):

    folder = ROOT / str(run_id)

    path = folder / "run.json"

    if not path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Investigation not found.",
        )

    return folder, json.loads(path.read_text(encoding="utf8"))


# 3. Uploaded file storage
def store(folder, upload, name, extensions, mb):

    extension = Path(upload.filename or "").suffix.lower()

    if extension not in extensions:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported file for {name}.",
        )

    if not upload.size or upload.size > mb * 1024**2:
        raise HTTPException(
            status_code=413,
            detail=(
                f"{name} must be nonempty "
                f"and at most {mb} MiB."
            ),
        )

    path = folder / (name + extension)

    with path.open("wb") as destination:

        shutil.copyfileobj(upload.file, destination)

    return path


# Diagnostic correlation configuration
# Values from .env are normally strings. This function converts them into floating-point numbers and rejects invalid settings
settings = dotenv_values(Path(__file__).resolve().parents[1] / ".env")

def read_window(name, default):

    try:
        value = float(os.getenv(name, settings.get(name, default)))

    except (ValueError, TypeError):
        raise ValueError(f"{name} must be a number.")

    if not math.isfinite(value) or value < 0:
        raise ValueError(f"{name} must be finite and non-negative.")

    return value

DIAGNOSTIC_PRE_WINDOW = read_window("DIAGNOSTIC_PRE_WINDOW_S", "0.1")
DIAGNOSTIC_POST_WINDOW = read_window("DIAGNOSTIC_POST_WINDOW_S", "0.1")

# 4. Measurement analysis
# no longer reject an entire recording simply because no suitable AEB signals were identified
def inspect(folder, side, upload, log, mapping=None):

    file = store(folder, upload, side, {".csv", ".mdf", ".mf4"}, 50)

    mapping = mapping or {}

    dataset, display, coverage, channels = (
        load_mapped_measurement(file, mapping)
    )

    info = {}

    for name, signal in display.items():

        timestamps = signal.timestamps

        if (
            not timestamps
            or len(timestamps) != len(signal.values)
            or not all(
                math.isfinite(float(t))
                for t in timestamps
            )
            or any(
                b <= a
                for a, b in zip(
                    timestamps,
                    timestamps[1:],
                )
            )
        ):
            raise ValueError(f"{side}: check timestamps for {name}.")

        info[name] = {"count": len(timestamps), "unit": signal.unit or ""}

    duration = None

    if display:

        duration = (
            max(s.timestamps[-1] for s in display.values())
            - min(s.timestamps[0] for s in display.values())
        )

    # Diagnostic recording
    events = None

    if log:

        log_path = store(folder, log, side + "_events", {".csv"}, 5)

        events = load_diagnostic_events(log_path)

        if any(
            not math.isfinite(event.timestamp)
            for event in events
        ):
            raise ValueError("Invalid diagnostic timestamp.")

    # Engineering metrics
    metrics = []
    warning = ""

    try:

        metrics = extract_aeb_metrics(dataset)

        if not metrics:

            warning = ("No AEB event could be extracted. Check signal availability and recording coverage. This does not establish a pass or fail verdict.")

        elif any(
            name not in dataset.signals
            for name in ("vehicle_speed", "ttc")
        ):

            warning = ("Some AEB metrics are unavailable. See signal mapping coverage.")

    except (ValueError, KeyError, TypeError) as exc:

        warning = f"Metrics unavailable: {exc}"

    # Preserve actual diagnostic correlations
    correlations = []

    if events is not None:

        correlations = correlate_aeb_diagnostics(
            metrics,
            events,
            pre_window=DIAGNOSTIC_PRE_WINDOW,
            post_window=DIAGNOSTIC_POST_WINDOW,
        )

    return {
        "file": file.name,
        "name": upload.filename,
        "duration": duration,
        "duration_scope": "loaded channel span",
        "signals": info,
        "recorded_channels": channels[:1000],
        "channel_count": len(channels),
        "mapping": mapping,
        "signal_coverage": coverage,
        "metrics": metrics,
        "warning": warning,
        "events": events,
        "correlations": correlations,
        "diagnostic_windows": {
            "pre_window_s": DIAGNOSTIC_PRE_WINDOW,
            "post_window_s": DIAGNOSTIC_POST_WINDOW,
        },
    }


# 5. RAG and vector database
def retriever(folder):

    from autotraceai.rag.vector_store import EngineeringVectorStore 
    from autotraceai.rag.retriever import EngineeringRetriever
    from autotraceai.rag.documents import load_knowledge_documents

    database = EngineeringVectorStore(database_path=folder / "vectors")

    marker = folder / "indexed"

    if (not marker.exists() and (folder / "pages").exists()):

        chunks = load_knowledge_documents(
            directory=folder / "pages",
            chunk_size=80,
            overlap=15,
        )

        database.index_documents(chunks)

        marker.touch()

    return EngineeringRetriever(database)

# @lru_cache(maxsize=1)? : It allows the application to reuse the initialized built-in knowledge retriever instead of rebuilding its vector database for every question.
# The index is temporary and rebuilt once per backend process when needed. Your existing investigation storage remains unchanged.
@lru_cache(maxsize=1)
def builtin_knowledge_retriever():

    from autotraceai.rag.vector_store import EngineeringVectorStore 
    from autotraceai.rag.retriever import EngineeringRetriever 
    from autotraceai.rag.documents import load_knowledge_documents 

    knowledge_path = (Path(__file__).resolve().parents[1] / "data" / "knowledge")

    if not knowledge_path.is_dir():
        return None

    if not any(knowledge_path.glob("*.md")):
        return None

    chunks = load_knowledge_documents(directory=knowledge_path, chunk_size=80, overlap=15)
    if not chunks:
        return None

    database = EngineeringVectorStore(database_path=Path(mkdtemp(prefix="autotrace-knowledge-")))

    database.index_documents(chunks)

    return EngineeringRetriever(database)

def retrieve_reference_pages(
    folder: Path,
    query: str,
    top_k: int = 3,
) -> list[dict]:

    limit = max(1, min(top_k, 5))

    pages = {
        path.name: path.read_text(encoding="utf-8")
        for path in sorted((folder / "pages").glob("*.md"))
    }

    if not query.strip() or not pages:
        return []

    # Normalize special Unicode characters in PDF text
    def tokens(text):
        return re.findall(
            r"[a-z0-9]+",
            unicodedata.normalize("NFKC", text).lower(),
        )

    stop_words = set(
        "a an and are as at be by can do does for from how i in "
        "is it of on or that the this to was what when where which "
        "who with would our your according definition definitions "
        "metric metrics document section compare explain implemented "
        "uploaded calculations calculation methods event boundaries "
        "differences".split()
    )

    terms = {
        t for t in tokens(query)
        if len(t) >= 3
        and not t.isdigit()
        and t not in stop_words
    }

    page_terms = {}
    heading_terms = {}

    for name, text in pages.items():

        body = text.partition("\n")[2] or text

        # Extract keywords and numbered section headings
        headings = re.findall(r"(?m)^[ \t]*\d+(?:\.\d+)+[ \t]+([^\n]+)", body)

        h = set()

        for heading in headings:
            words = tokens(heading)
            h.update(words)

            if len(words) >= 2:
                h.add("".join(word[0] for word in words))

        heading_terms[name] = h
        page_terms[name] = set(tokens(body)) | h

    weights = {}

    for term in terms:

        df = sum(
            term in vocabulary
            for vocabulary in page_terms.values()
        )

        # Give more importance to less frequently occurring technical terms using IDF weighting
        weights[term] = math.log(1 + (len(pages) - df + 0.5) / (df + 0.5))

    # Heading score multiplier : Prioritize sections explicitly titled Speed reduction or Time-to-Collision
    def score(name):
        return (
            sum(weights[t] for t in terms & page_terms[name])
            + 3 * sum(
                weights[t] for t in terms & heading_terms[name]
            )
        )

    ranked = sorted(pages, key=score, reverse=True)

    lexical = [name for name in ranked if score(name) > 0]

    vector_hits = jsonable_encoder(retriever(folder).retrieve(query, top_k=limit))

    semantic = [
        hit["source"]
        for hit in vector_hits
        if hit["source"] in pages
    ]

    order = lexical[:max(1, limit - 1)] + semantic + lexical

    # Remove duplicate retrieved pages while preserving their ranking
    selected = list(dict.fromkeys(order))[:limit]

    # page level retrieval: Preserve mathematical definitions and surrounding explanations
    return [
        {
            "chunk_id": Path(name).stem + "_page",
            "source": name,
            "content": pages[name][:12000],
            "truncated": len(pages[name]) > 12000,
        }
        for name in selected
    ]

# 6. PDF text extraction
def extract_pages(folder, documents):

    if len(documents) > 5:
        raise ValueError("Select up to five PDFs.")

    sources = {}

    for index, document in enumerate(documents, start=1):

        path = store(folder, document, f"doc{index}", {".pdf"}, 10)

        pages = folder / "pages"

        pages.mkdir(exist_ok=True)

        try:

            pdf = PdfReader(path)

            if pdf.is_encrypted or len(pdf.pages) > 150:
                raise ValueError("Encrypted or oversized PDF.")

            extracted_pages = []

            for number, page in enumerate(pdf.pages, start=1):

                content = (page.extract_text() or "").strip()

                if content:

                    output_path = (pages / f"doc{index}_page_{number}.md")

                    output_path.write_text(
                        f"{document.filename} "
                        f"· page {number}\n{content}",
                        encoding="utf8",
                    )

                    extracted_pages.append(number)

            if not extracted_pages:
                raise ValueError("No readable text found.")

            sources[f"doc{index}"] = {
                "name": document.filename,
                "pages": extracted_pages,
                "total": len(pdf.pages),
            }

        except Exception as exc:

            raise ValueError("Use a readable text PDF up to " f"150 pages: {document.filename}") from exc

    return sources

# The frontend can inspect the selected file and populate signal selection dropdowns before starting the investigation
@app.post("/api/measurements/channels")
def measurement_channels(measurement: UploadFile):

    with TemporaryDirectory() as directory:

        path = store(Path(directory), measurement, "recording", {".csv", ".mdf", ".mf4"}, 50)

        try:

            channels = discover_channels(path)

            return {
                "format": path.suffix.lower(),
                "channels": channels[:1000],
                "total": len(channels),
                "truncated": len(channels) > 1000,
            }

        except (ValueError, KeyError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

# This validates the configuration received from React before it reaches the measurement engine        
def parse_mapping(text):

    try:

        if len(text) > 16000:
            raise ValueError("Mapping configuration is too large.")

        mapping = json.loads(text)

        allowed = {"timestamp", "vehicle_speed", "relative_distance", "ttc", "aeb_state", "preview"}

        if not isinstance(mapping, dict):
            raise ValueError("Mapping must be an object.")

        for target, rule in mapping.items():

            if target not in allowed:
                raise ValueError(f"Unknown mapping target: {target}")

            if not isinstance(rule, dict):
                raise ValueError("Invalid signal mapping.")

            for field, value in rule.items():

                if field in {"source", "unit"}:
                    if not isinstance(value, str):
                        raise ValueError("Invalid signal or unit.")

                elif field == "states" and target == "aeb_state":
                    if not isinstance(value, dict) or not all(
                        isinstance(k, str) and v in ("OFF", "ON")
                        for k, v in value.items()
                    ):
                        raise ValueError("Invalid AEB state mapping.")

                else:
                    raise ValueError(f"Unknown mapping field: {field}")

        return mapping

    except (ValueError, TypeError) as exc:

        raise HTTPException(status_code=422, detail=f"Invalid mapping configuration: {exc}") from exc        

# 7. Create investigation endpoint
@app.post("/api/runs")
def create_run(

    baseline_measurement: UploadFile | None = None,
    candidate_measurement: UploadFile | None = None,
    baseline_diagnostics: UploadFile | None = None,
    candidate_diagnostics: UploadFile | None = None,
    baseline_results: UploadFile | None = None,
    candidate_results: UploadFile | None = None,
    documents: list[UploadFile] = File(default=[]),
    confirmed: bool = Form(False),
    test_id: str = Form(""),
    baseline_mapping: str = Form("{}"),
    candidate_mapping: str = Form("{}"),
    architecture: Literal["single", "multi"] = Form("single"),

):

    if not confirmed:
        raise HTTPException(
            status_code=422,
            detail=("Confirm recording IDs, clocks and units first."),
        )

    if not (
        baseline_measurement or candidate_measurement
    ):
        raise HTTPException(status_code=422, detail="Select a recording.")

    if bool(baseline_results) != bool(candidate_results):

        raise HTTPException(status_code=422, detail="Supply both Excel files or neither.")

    test = None

    # Compare uploaded Excel releases

    if baseline_results:

        pair = compare_workbooks(baseline_results, candidate_results)

        test = next(
            (
                row
                for row in pair["rows"]
                if row["test_id"] == test_id.strip()
            ),
            None,
        )

        if not test:

            raise HTTPException(
                status_code=422,
                detail=("Enter a test ID shared by both workbooks."),
            )

        test.update(baseline_version=pair["baseline_version"], candidate_version=pair["candidate_version"])

    mappings = {
    "baseline": parse_mapping(baseline_mapping),
    "candidate": parse_mapping(candidate_mapping),
    }

    # Create unique investigation directory
    folder = ROOT / str(uuid4())
    folder.mkdir()

    try:

        records = {}

        for side, file, log in [
            ("baseline", baseline_measurement, baseline_diagnostics),
            ("candidate", candidate_measurement, candidate_diagnostics),
        ]:

            if log and not file:
                raise ValueError(f"Missing {side} recording for the diagnostic log.")
            
            # Now each software release can have different signal names and units
            if file:
                records[side] = inspect(folder, side, file, log, mapping=mappings[side])

        data = {
            "id": folder.name,
            "records": records,
            "test": test,
            "architecture": architecture,
            "docs": extract_pages(
                folder,
                documents,
            ),
            "turns": [],
        }

        write(folder / "run.json", data)

        return read(folder.name)[1]

    except Exception as exc:

        shutil.rmtree(
            folder,
            ignore_errors=True,
        )

        if isinstance(exc, HTTPException):
            raise

        if isinstance(exc, (ValueError, KeyError, IndexError)):
            raise HTTPException(
                status_code=422,
                detail=str(exc),
            ) from exc

        raise


# 8. Resume investigation endpoint
@app.get("/api/runs/{run_id}")
def resume(run_id: UUID):

    return read(run_id)[1]

def reload_record(folder, record):

    path = folder / record["file"]

    # Older saved investigations
    if "mapping" not in record:
        dataset = load_measurement(path)

        return dataset, dataset.signals

    dataset, display, _, _ = load_mapped_measurement(path, record["mapping"])

    return dataset, display
# 9. Signal visualization endpoint
@app.get("/api/runs/{run_id}/trace")
def trace(run_id: UUID, side: Literal["baseline", "candidate"], name: str, offset: int = 0):

    folder, run = read(run_id)

    record = run["records"].get(side)

    if not record or name not in record["signals"]:

        raise HTTPException(
            status_code=404,
            detail="Unknown signal.",
        )

    if not (0 <= offset < record["signals"][name]["count"]):

        raise HTTPException(status_code=422, detail="Invalid sample offset.")

    # This is necessary because the visualization must use the same normalized signal and unit that were used during engineering analysis
    dataset, display = reload_record(folder, record)

    if name not in display:
        raise HTTPException(status_code=404, detail="Signal is unavailable.")
    signal = display[name]

    end = offset + 5000

    return clean({
        "x": list(
            signal.timestamps[offset:end]
        ),
        "y": list(
            signal.values[offset:end]
        ),
    })

# 10. Knowledge retrieval endpoint
@app.get("/api/runs/{run_id}/search")
def search(run_id: UUID, q: str):

    folder, run = read(run_id)

    if not run["docs"] or not q.strip():
        return []

    with LOCK:

        knowledge = retriever(folder)

        return knowledge.retrieve_reference_pages(folder, q.strip(), top_k=3)

# 11. AI question schema

class Question(BaseModel):

    query: str = Field(
        min_length=1,
        max_length=3000,
    )


# Identify expected engineering tools
# This prevents a successful baseline tool execution from incorrectly satisfying a candidate investigation
def expected_tools(query, records, paired, has_docs):

    q = query.lower()

    named = set(
        re.findall(r"\b(baseline|candidate)\b", q)
    )

    sides = [
        side for side in records
        if not named or side in named
    ]

    expected = []

    rules = {
        "analyze_measurement": (
            r"\b(signals?|channels?|samples?|sampling|"
            r"units?|recording duration|mappings?|mapped)\b"
        ),

        "extract_engineering_metrics": (
            r"\b(ttc|time[- ]to[- ]collision|"
            r"activation|deactivation|active duration|"
            r"speed (reduction|drop)|acceleration|"
            r"deceleration|metrics?)\b"
        ),

        "correlate_diagnostics": (
            r"\b(diagnostics?|faults?|warnings?|dtcs?)\b"
        ),
    }

    # AEB functional assessment requires measurement
    # availability and engineering metric evidence.

    aeb_assessment = (
        re.search(
            r"\b(aeb|automatic emergency braking)\b", q
        )
        and re.search(
            r"\b(fail(?:ed|s|ure|ures)?|pass(?:ed|es)?|"
            r"performance|functionality|verdicts?|"
            r"operated|operating|work(?:ed|ing)?)\b",
            q,
        )
    )

    for tool, pattern in rules.items():

        if re.search(pattern, q) or (
            aeb_assessment and tool in {
                "analyze_measurement",
                "extract_engineering_metrics",
            }
        ):
            expected.extend(
                (tool, side) for side in sides
            )

    # Software release comparison

    if paired and re.search(
        r"\b(regressions?|verdicts?|pass(?:ed|es)?|"
        r"fail(?:ed|s)?|compare releases)\b", q
    ):
        expected.append(
            ("compare_software_releases", None)
        )

    # Knowledge retrieval is no longer dependent
    # on whether the user uploaded PDFs.

    if re.search(
        r"\b(knowledge|rag|requirements?|specifications?|"
        r"pdfs?|documents?|engineering significance|"
        r"technical background|definitions?|define|"
        r"what is (?:aeb|ttc|time[- ]to[- ]collision)|"
        r"what does (?:aeb|ttc) mean)\b",
        q,
    ):
        expected.append(
            ("search_engineering_knowledge", None)
        )

    return list(dict.fromkeys(expected))


# Validate executed engineering tools
def coverage_note(expected, bundle):

    completed = set()
    knowledge_passages = False

    for record in bundle.get("evidence", []):

        if record.get("status") != "success":
            continue

        tool = record["tool"]

        side = (record.get("arguments") or {}).get("release")

        completed.add((tool, side))

        if tool == "search_engineering_knowledge":

            result = record.get("result")

            try:
                if isinstance(result, str):
                    result = json.loads(result)

            except (TypeError, ValueError):
                continue

            if (
                isinstance(result, dict)
                and result.get("retrieved_chunks")
            ):
                knowledge_passages = True

    missing = [
        f"{tool} ({side})" if side else tool
        for tool, side in expected
        if (tool, side) not in completed
    ]

    notes = []

    if missing:
        notes.append(
            "No successful tool result for "
            + ", ".join(missing)
            + "."
        )

    knowledge = ("search_engineering_knowledge", None)

    if (
        knowledge in expected
        and knowledge in completed
        and not knowledge_passages
    ):
        notes.append("Knowledge retrieval returned no passages.")

    report = bundle["report"]

    # Withhold conclusions when required coverage
    # is incomplete.

    if notes:

        report["summary"] = {
            "text": (
                "Required engineering evidence was not obtained. "
                "No verified conclusion is issued in this turn."
            ),
            "evidence_refs": [],
        }

        for field in (
            "confirmed_findings",
            "relevant_requirements",
            "possible_causes",
            "recommended_checks",
        ):
            report[field] = []

        report["limitations"] = notes + [
            (
                "Collected tool outputs are preserved for review. "
                "Incomplete evidence is not a pass/fail verdict."
            )
        ]

    # Withhold summaries that have no evidence references.

    elif expected and not report["summary"].get("evidence_refs"):

        notes.append(
            "The generated summary had no evidence "
            "references and was withheld."
        )

        report["summary"] = {
            "text": (
                "Review the evidence-linked findings "
                "and limitations below."
            ),
            "evidence_refs": [],
        }

        report.setdefault("limitations", []).extend(notes)

    if notes:
        return "\n\n**Coverage warning** " + " ".join(notes)

    return ""

# Recording-only investigation tools

def recording_tools(run, search):

    """
    Provide measurement evidence when a complete
    release comparison is unavailable.
    """

    from langchain_core.tools import tool

    records = run["records"]


    def evidence(side, fields):

        record = records.get(side)

        if record is None:

            return json.dumps({
                "unavailable":
                    side + " recording was not supplied"
            })

        return json.dumps({

            "release": side,

            "file": record["name"],

            **{
                key: record.get(key)
                for key in fields
            }

        }, ensure_ascii=False)


    @tool
    def analyze_measurement(release: Literal["baseline", "candidate"]) -> str:

        """Return recorded duration, signals, sample counts and units."""

        return evidence(release, ["metrics", "signal_coverage", "warning"])


    @tool
    def extract_engineering_metrics(
        release: Literal["baseline", "candidate"]
    ) -> str:

        """Return AEB events and extracted engineering metrics."""

        return evidence(
            release,
            [
                "metrics",
                "warning"
            ]
        )


    @tool
    def correlate_diagnostics(release: Literal["baseline", "candidate"]) -> str:

        """
        Return the full recorded diagnostic log,
        configured correlation windows and
        temporally correlated AEB diagnostic events.

        Events outside the correlation window may
        still exist in the original diagnostic log.
        """

        return evidence(
            release,
            [
                "events",
                "correlations",
                "diagnostic_windows",
                "warning"
            ]
        )

    @tool
    def compare_software_releases() -> str:

        """Explain why a full paired comparison is unavailable."""

        return json.dumps({

            "available": False,

            "recordings": list(records),

            "reason": (
                "Two recordings and comparable "
                "verdicts are required."
            ),

            "workbook_status": (
                run.get("test") or {}
            ).get("classification")

        })


    return [
        analyze_measurement,
        extract_engineering_metrics,
        correlate_diagnostics,
        compare_software_releases,
        search
    ]


# 12. AI investigation endpoint

@app.post("/api/runs/{run_id}/ask")
def ask(run_id: UUID, body: Question):

    from langchain_core.tools import tool

    query = body.query.strip()

    if not query:

        raise HTTPException( status_code=422, detail="Enter a question." )


    load_dotenv( Path(__file__).resolve().parents[1] / ".env" )


    with LOCK:

        folder, run = read(run_id)
        test = run.get("test")
        records = run["records"]

        if not records:
            raise HTTPException(status_code=422, detail="Open a recording first.")

        # Determine whether full comparison is possible
        paired = (

            {"baseline", "candidate"}.issubset(records)

            and

            (test or {}).get("classification") in {
                "regression",
                "improvement",
                "unchanged"
            }

        )


        # PDF knowledge retrieval tool
        @tool
        def search_engineering_knowledge(
            query: str,
            top_k: int = 3,
        ) -> str:

            """Search uploaded references and built-in engineering knowledge."""

            limit = max(1, min(top_k, 5))
            hits = []

            # Prioritize user-uploaded reference documents.

            if run["docs"]:

                uploaded_hits = retrieve_reference_pages(
                    folder,
                    query,
                    top_k=limit,
                )

                hits.extend([
                    {
                        **hit,
                        "source_type": "uploaded_pdf",
                        "source_authority": "Uploaded reference, unverified",
                    }
                    for hit in uploaded_hits
                ])

            # Fill remaining retrieval capacity using the
            # built-in engineering knowledge base.

            remaining = limit - len(hits)

            if remaining > 0:

                knowledge = builtin_knowledge_retriever()

                if knowledge is not None:

                    builtin_hits = jsonable_encoder(knowledge.retrieve( query, top_k=remaining))

                    hits.extend([
                        {
                            **hit,
                            "source_type": "builtin_knowledge",
                            "source_authority": (
                                "Illustrative engineering knowledge"
                            ),
                        }
                        for hit in builtin_hits
                    ])

            return json.dumps(
                jsonable_encoder({
                    "query": query,
                    "sources": run["docs"],
                    "retrieved_chunks": hits,
                    "knowledge_available": bool(hits),
                    "source_authority": (
                        "Uploaded references and illustrative "
                        "engineering knowledge are not proof "
                        "of measured vehicle performance."
                    ),
                })
            )


        try:

            from autotraceai.ai.llm import create_llm
            from autotraceai.ai.sessions import open_session_graph, run_session_turn

            # ----------------------------------
            # Mode 1: Full regression analysis
            # ----------------------------------

            if paired:

                from autotraceai.ai.tools import InvestigationRun, build_engineering_tools
                from autotraceai.analysis.test_result import TestVerdict

                def make_run(side):

                    path = folder / records[side]["file"]

                    log = folder / (side + "_events.csv")

                    dataset, _ = reload_record(folder, records[side])

                    return InvestigationRun(

                        dataset=dataset,
                        test_id=test["test_id"],
                        scenario_id=test[ side + "_scenario" ],
                        software_version=test[ side + "_version" ],
                        configuration_id=test[ side + "_configuration" ],
                        verdict=TestVerdict( test[side + "_verdict"] ),
                        diagnostics=(load_diagnostic_events(log) if log.exists() else None)
                    )

                tools = build_engineering_tools(
                    make_run("baseline"),
                    make_run("candidate"),
                    retriever(folder)
                )

                # Both investigation modes now receive the diagnostic results calculated using the configured window. This avoids a situation where the dashboard uses 500 ms while the AI independently calculates correlations using the older 100 ms default.
                # This makes both investigation architectures use the same recorded measurement and metric evidence, while preserving the original regression comparison tool
                shared_tools = {
                    item.name: item
                    for item in recording_tools(run, search_engineering_knowledge)
                        if item.name != "compare_software_releases"
                }

                tools = [shared_tools.get(item.name, item) for item in tools]

                prompt = query

            # ----------------------------------
            # Mode 2: Recording-only analysis
            # ----------------------------------

            else:

                tools = recording_tools(run, search_engineering_knowledge)

                prompt = (
                    "Recording-only investigation. "
                    "Available recordings: "
                    + ", ".join(records)
                    + ". Use tools for these recordings only. "
                    "Report missing evidence. "
                    "Do not infer a regression or pass/fail verdict. "
                    "Question: "
                    + query
                )

                prompt = (
                "Use signal mapping coverage as engineering evidence. "
                "An available signal does not guarantee a valid metric. "
                "Never infer unavailable signal values or unknown units. "
                "Signals labelled recorded: are original visualization "
                "channels, not necessarily normalized engineering signals. "
                "Missing AEB evidence does not establish that AEB failed "
                "or that no AEB activation occurred. "
                "Distinguish unavailable metrics from zero values. "
                "Recording duration may describe only loaded channels."
                "Our metric engine uses recorded TTC values. "
                "It does not independently calculate TTC from "
                "distance and relative velocity. "
                "Missing signals do not establish sensor failure "
                "or signal filtering. "
                "Do not claim absence of diagnostic faults when "
                "diagnostic evidence was not supplied or inspected. "
                "Distinguish explicitly configured units from "
                "original recording metadata.\n"
                + prompt
            )

            # Determine expected tool coverage
            expected = expected_tools(query=query, records=records, paired=paired, has_docs=bool(run["docs"]))

            if expected:

                required = ", ".join(
                    f"{tool} (release={side})" if side else tool
                    for tool, side in expected
                )

                prompt += (
                    "\n\nRequired current-turn tool calls: "
                    + required +
                    ". Execute these tools before report generation. "
                    "Support engineering claims and factual summaries "
                    "with current-turn evidence references. "
                    "Do not claim that knowledge was retrieved if "
                    "the retrieval tool returned no passages. "
                    "Missing measurement evidence does not establish "
                    "a system failure or pass/fail verdict."
                )
            
            if expected:

                required_calls = ", ".join(
                    f"{tool} (release={side})" if side else tool
                    for tool, side in expected
                )

                prompt = (
                    "Before generating the investigation report, "
                    "execute all of the following required tools "
                    "during the current investigation turn: "
                    + required_calls
                    + ". Do not rely solely on previous conversation "
                    "history as engineering evidence. "
                    "Use the returned tool results to support findings. "
                    "If a tool reports unavailable evidence, "
                    "explain that limitation.\n\n"
                    + prompt
                )

            # ----------------------------------
            # Run existing LangGraph agent
            # ----------------------------------

            with open_session_graph(
                llm=create_llm(),
                tools=tools,
                db_path=folder / "chat.sqlite",
                architecture=run.get("architecture", "single")
            ) as graph:

                state = run_session_turn(
                    graph=graph,
                    session_id=str(run_id),
                    query=prompt
                )

            # ----------------------------------
            # Validate response
            # ----------------------------------

            report = state.get("report")
            if (not isinstance(report, str) or not report.strip()):

                raise HTTPException(
                    status_code=502,
                    detail=("The agent returned no report. Check the backend log.")
                )

            # ----------------------------------
            # Save conversation
            # ----------------------------------

            # Convert structured evidence into a dictionary
            bundle = jsonable_encoder(state["structured_report"])

            # Verify tool execution coverage
            warning = coverage_note(expected=expected, bundle=bundle)

            if warning:
                from autotraceai.ai.reports import render_markdown
                report = render_markdown(bundle)

            turn = {
                "query": query,
                "report": report,
                "structured": bundle,
            }

            run["turns"].append(jsonable_encoder(turn))
            write(folder / "run.json", run)

            return read(run_id)[1]["turns"][-1]

        except HTTPException:
            raise

        except Exception as exc:

            import logging

            logging.exception("Investigation failed")
            status = getattr(exc, "status_code", None)

            if status in (401, 403):

                raise HTTPException(
                    status_code=502,
                    detail=("Check the API key and model access in .env.")
                ) from exc


            if status == 429:

                raise HTTPException(
                    status_code=429,
                    detail=("Model quota or request limit reached. Check API usage.")
                ) from exc


            raise HTTPException(
                status_code=502,
                detail=("AI investigation failed. " "Check Terminal 1 for the traceback.")
            ) from exc
        

# ==========================================
# Delete investigation conversation
# ==========================================

@app.delete("/api/runs/{run_id}/chat")
def delete_chat(run_id: UUID):

    with LOCK:

        folder, run = read(run_id)

        if run.get("chat_deleted"):
            raise HTTPException(status_code=410, detail="This conversation has been deleted.")

        try:

            # Remove LangGraph conversation memory

            for suffix in ("", "-wal", "-shm", "-journal"):

                database = folder / ("chat.sqlite" + suffix)

                database.unlink(missing_ok=True)


            # Remove conversation messages

            run["turns"] = []

            # Mark conversation as deleted

            run["chat_deleted"] = True

            # Save updated investigation metadata

            write(folder / "run.json", run)


        except OSError as exc:

            raise HTTPException(

                status_code=500,

                detail=("Could not finish deleting the chat. Please retry.")
            ) from exc


    return {"deleted": True}