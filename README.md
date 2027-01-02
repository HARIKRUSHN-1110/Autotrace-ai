# AutoTrace AI

### Agentic AI for Automotive Software Regression Analysis

AutoTrace AI is an AI-powered engineering investigation
platform designed to support automotive software validation,
ADAS testing, and post-test failure analysis.

The system combines deterministic engineering algorithms,
automotive measurement processing, retrieval-augmented
generation (RAG), and LangGraph-based agent orchestration
to investigate software regressions and generate
evidence-grounded engineering reports.

## Application Demo

[Watch the AutoTrace AI demonstration](docs/demo/autotrace-ai-demo.mp4)

The demonstration covers software regression detection,
engineering metric extraction, diagnostic correlation,
AI-based investigation, and missing evidence handling.

[Application](https://autotrace-ai-beta.vercel.app/)

## Problem Statement

Automotive software testing generates large volumes of
measurement recordings, diagnostic logs, test results,
and technical documentation.

When a new software release introduces a regression,
engineers must manually:

- Compare baseline and candidate software releases.
- Analyze recorded vehicle signals.
- Investigate diagnostic events.
- Extract engineering performance metrics.
- Review technical requirements.
- Identify possible root causes.

AutoTrace AI assists engineers by bringing these
activities together into a unified investigation workflow.

The initial use case focuses on Automatic Emergency
Braking (AEB) software validation.

## Core Capabilities

### Automotive Measurement Processing

- CSV, MDF and MF4 measurement support
- Timestamp validation
- Sampling frequency and jitter analysis
- Missing sample detection
- Signal synchronization and interpolation
- Physical plausibility validation
- Rate-of-change validation
- Noise and spike detection
- Configurable signal mapping
- Engineering unit conversion
- Graceful handling of unavailable signals

### Engineering Intelligence

- Baseline and candidate software comparison
- Excel-based test result analysis
- Software regression detection
- AEB event detection
- Activation and deactivation timing
- Minimum time-to-collision (TTC)
- Vehicle speed reduction
- Average acceleration
- Configurable diagnostic event correlation
- Engineering metric provenance tracking

### Agentic AI

- LangGraph-based investigation workflow
- LLM tool calling
- Single-agent investigation
- Specialized engineering and knowledge agents
- Shared investigation state
- Session management and conversation memory
- Retrieval-augmented generation
- Evidence-grounded structured reports
- Evidence reference validation
- Agent architecture benchmarking
- Current-turn tool execution coverage validation
- Safe report fallback for failed evidence validation
- Built-in engineering knowledge and uploaded PDF retrieval

## System Architecture

```mermaid
flowchart TD
    A["Testing Engineer"] --> B["React Frontend"]
    B --> C["FastAPI Backend"]

    C --> D["Automotive Measurement Processing"]
    D --> E["Deterministic Engineering Intelligence"]

    C --> F["Built-in Knowledge and Reference PDFs"]
    F --> G["Document Chunking and Embeddings"]
    G --> H["ChromaDB Vector Store"]
    H --> R["Knowledge Retrieval"]

    C --> P["Expected Tool Coverage Planning"]
    P --> I["LangGraph Investigation"]

    I --> S["Single Agent or Specialized Agents"]
    I <--> K["Shared Investigation State and Session Memory"]

    S --> J["LLM Tool Calling"]
    J <--> D
    J <--> E
    J <--> R

    S --> L["Structured Report Generation"]
    L --> M["Evidence Reference and Scope Validation"]
    M --> N["Tool Coverage Verification"]

    N --> O["Validated or Limited Investigation Report"]
    O --> B
```

AutoTrace AI follows a hybrid engineering and AI architecture.
Deterministic algorithms process automotive measurements and
calculate engineering metrics, while LangGraph orchestrates
LLM-based investigations through engineering and knowledge
retrieval tools.

The single-agent architecture is used by default. An optional
multi-agent architecture separates engineering investigation
and knowledge retrieval tasks using shared investigation state.

Engineering knowledge is retrieved from built-in documents
and user-uploaded reference PDFs. Evidence validation and
tool coverage checks help prevent unsupported conclusions.


## Investigation Workflow

```mermaid
flowchart TD
    A["Upload Recordings and Optional Supporting Files"] --> B["Discover and Map Signals"]
    B --> C["Validate and Normalize Available Signals"]
    C --> D["Extract Available Engineering Metrics"]

    D --> E{"Comparable Releases Available?"}

    E -->|Yes| F["Compare Software Releases and Metrics"]
    E -->|No| G["Recording-Only Analysis"]

    F --> H["Correlate Diagnostic Events if Available"]
    G --> H

    H --> I["Engineering Dashboard and User Query"]
    I --> J["Determine Expected Engineering and Knowledge Tools"]
    J --> K["LangGraph AI Investigation"]

    K --> L["Collect Engineering and Retrieved Knowledge Evidence"]
    L --> M["Generate Structured Investigation Report"]

    M --> N{"Evidence Validation Passed?"}
    N -->|Yes| P{"Required Tool Coverage Complete?"}
    N -->|First Failure| O["Request One Report Correction"]
    O --> M

    N -->|Correction Failed| Q["Generate Limited Report"]
    P -->|No| Q
    P -->|Yes| R["Return Validated Report"]

    Q --> S["Display Report, Evidence and Limitations"]
    R --> S

    S -->|Follow-up Investigation| I
```

The AI agent invokes engineering and knowledge retrieval tools
depending on the user's investigation query and available
evidence. Not every investigation requires all processing
or comparison steps.

Missing signals, unavailable engineering metrics, unsuccessful
tool executions, and incomplete evidence are explicitly handled
rather than treated as proof of system failure.

If report validation fails after one correction attempt, or
required tool coverage is incomplete, the system withholds
unsupported conclusions and returns a limited investigation
report while preserving collected evidence.

Investigation history and session memory support follow-up
questions without requiring the engineer to restart the
entire investigation.

## Supported Input Formats

| Format | Purpose |
|---|---|
| CSV | Automotive measurement signals |
| MDF / MF4 | Automotive measurement recordings |
| XLSX | Software test results |
| CSV | Diagnostic event logs |
| PDF | Requirements and reference documents |

Recorded signal names can be mapped to normalized
engineering signals, with configurable unit conversion.

Unavailable signals are explicitly identified rather than
replaced with fabricated measurement values.

## Agent Architecture

AutoTrace AI implements two investigation architectures.

### Single-Agent Architecture (Default)

One agent accesses engineering and knowledge retrieval
tools to investigate the user's query.

### Multi-Agent Architecture (Optional)

Specialized engineering and knowledge agents perform
separate investigation tasks using shared state.

A reporting component combines their findings into
a structured investigation report.

```mermaid
flowchart TD
    A["User Investigation Query"] --> B{"Selected Architecture"}

    B --> C["Single Agent"]
    C --> D["Engineering and Knowledge Tools"]

    B --> E["Engineering Agent"]
    E --> F["Knowledge Agent"]
    F --> G["Shared Investigation State"]

    D --> H["Structured Report"]
    G --> H
    H --> I["Evidence Validation"]
```

## Comparative Agent Evaluation

Both architectures were evaluated using scenarios
covering regression detection, engineering metrics,
diagnostic investigation, negative controls, and
missing evidence.

The expanded benchmark consisted of:

- 8 investigation scenarios
- 2 repetitions per scenario
- 32 intended investigation runs
- 13 successfully paired comparisons

| Metric | Single Agent | Multi-Agent |
|---|---:|---:|
| Factual accuracy | 100% | 100% |
| Evidence grounding | 98.46% | 96.26% |
| Completeness | 97.12% | 96.35% |
| Unverifiable claim indicator | 11.16% | 12.89% |
| Average execution time | 11.65 s | 12.94 s |
| Average token usage | 5,014 | 6,905 |
| Successful investigations | 15/16 | 14/16 |

Factual accuracy refers to judged, verifiable claims,
not the correctness of every generated statement.

Based on these benchmark results, the single-agent
architecture was selected as the default because it
provided comparable investigation quality with lower
latency, token consumption, and implementation complexity.

The multi-agent architecture remains available for
comparative evaluation.

These results represent a limited project benchmark
and do not establish universal architectural superiority.

## Application Screenshots

### Investigation Setup

![Investigation setup](docs/screenshots/homepage.png)

### Software Regression Analysis

![Regression analysis](docs/screenshots/regression-analysis.png)

### Automotive Signal Visualization

![Signal visualization](docs/screenshots/signal-visualization.png)

### Diagnostic Event Correlation

![Diagnostic correlation](docs/screenshots/diagnostic-correlation.png)

### Configurable Signal Mapping

![Signal mapping](docs/screenshots/signal-mapping.png)

### AI Investigation Report

![AI investigation](docs/screenshots/ai-investigation.png)

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core engineering and AI implementation |
| Pandas / NumPy | Measurement and numerical processing |
| asammdf | MDF and MF4 measurement processing |
| LangChain | LLM integration and tool calling |
| LangGraph | Agent orchestration and state management |
| ChromaDB | Vector database for knowledge retrieval |
| OpenAI-compatible LLM | Engineering investigation and report generation |
| Pydantic | Structured output and data validation |
| FastAPI | Backend REST API |
| React | Interactive frontend |
| Vite | Frontend development and build system |
| Pytest | Automated testing |
| Vercel | Frontend deployment |
| Railway | Backend deployment |

## Testing and Validation

The project includes automated tests for measurement
processing, engineering algorithms, regression analysis,
signal mapping, AI orchestration, and report evaluation.

A recorded development test run passed 363 tests.

End-to-end testing also covered:

- Complete regression investigation
- Diagnostic correlation
- Session memory
- Missing evidence handling
- Invalid input handling
- Frontend and session persistence
- Multi-agent investigation

## Local Development

Clone the repository and create a Python virtual
environment.

Install the dependencies:

```bash
pip install -r requirements.txt
pip install -e .
```

Configure the required backend environment variables,
including the selected LLM provider credentials.

Start the backend from the project root:

```bash
python -m uvicorn backend.live:app --reload
```

Start the frontend in a separate terminal:

```bash
cd frontend
npm install
npm run dev
```

Run the automated tests:

```bash
python -m pytest
```

## Limitations

- The initial engineering analysis focuses on AEB.
- Measurement analysis requires compatible signal
  definitions and correct unit mapping.
- Missing signals may prevent metric extraction.
- Diagnostic correlation does not establish causation.
- Retrieved knowledge may include illustrative or
  synthetic engineering requirements.
- AI-generated findings require engineering review.
- The system does not establish formal safety or
  regulatory compliance.

AutoTrace AI is an engineering decision-support tool,
not a replacement for certified automotive validation
systems.

The hosted demonstration may be temporarily unavailable
due to backend hosting restrictions.