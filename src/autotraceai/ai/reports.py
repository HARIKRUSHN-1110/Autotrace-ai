# this file only implement the report schema including structured standardized reports, schema validation, human readable

import json
from pathlib import Path
from uuid import uuid4
from pydantic import BaseModel, ConfigDict
from langchain_core.messages import AIMessage, ToolMessage, HumanMessage, SystemMessage
from .prompts import STRUCTURED_REPORT_PROMPT
import re

# using 'pydantic' because previously, LLM returned a complete report in natural language. Now every engineering finding will follow a defined structure

# defines the structure of an individual finding
# ConfigDict(extra=forbid): rejects unexpected fields
class ReportItem(BaseModel):

    model_config = ConfigDict(extra="forbid")
    text: str
    evidence_refs: list[str]

# defines the complete report structure
class InvestigationReport(BaseModel):

    model_config = ConfigDict(extra="forbid")
    summary: ReportItem
    confirmed_findings: list[ReportItem]
    relevant_requirements: list[ReportItem]
    possible_causes: list[ReportItem]
    recommended_checks: list[ReportItem]
    limitations: list[str]

# implementing evidence extraction
def extract_tool_evidence(messages):

    tool_calls = {}
    evidence = []

    for message in messages:

        if isinstance(message, AIMessage):

            for call in message.tool_calls:
                tool_calls[call["id"]] = call

        elif isinstance(message, ToolMessage):

            call = tool_calls.get(message.tool_call_id, {})
            
            # status: consists 'success' or 'error' -> tool executed successfully or not
            evidence.append({
                "tool": message.name or call.get("name"),
                "tool_call_id": message.tool_call_id,
                "arguments": call.get("args", {}),
                "result": message.content,
                "status": message.status,
            })

    return evidence

# implementing the evidence catalog
# e.g  E01: Diagnostic correlation
#           correlate_diagnostics
#           RADAR_TIMEOUT - 80 ms before AEB activation.
#      E02: Engineering knowledge
#           search_engineering_knowledge
#           Radar timeout explanation from radar_diagnostics.md.

#      Possible cause: Delayed radar messages may have affected object availability during AEB processing. [E01, E02]
# original API generated tool call IDs remain available internally. The engineer sees readable references like E01 and E02
def build_evidence_catalog(evidence):

    return [
        {
            **record,
            "reference": f"E{index:02d}",
        }
        for index, record in enumerate(evidence, start=1)
    ]

# evidence validation
# it is important because suppose the actual evidence catalog contains only E01 and E02, but the LLM references E09. deterministic validation function will detect the invalid reference
def validate_evidence_references(report: InvestigationReport, catalog):

    valid_refs = {
        record["reference"]
        for record in catalog
        if record["status"] == "success"
    }

    grounded_items = (report.confirmed_findings + report.relevant_requirements + report.possible_causes)

    for item in grounded_items:

        if not item.evidence_refs:
            raise ValueError(f"Missing evidence reference: {item.text}")

    all_items = ([report.summary] + grounded_items + report.recommended_checks)

    for item in all_items:

        invalid_refs = (set(item.evidence_refs) - valid_refs)
        if invalid_refs:
            raise ValueError(f"Invalid evidence references: {invalid_refs}")

# Added after regression testing for safe guardrails
# function examines every textual section of the investigation report for prohibited formal assessment language
# re.compile() creates a pattern, and .search() checks whether that pattern occurs in the report text
def enforce_formal_assessment_scope(report: InvestigationReport) -> InvestigationReport:

    limitation = ("Formal compliance cannot be determined by AutoTrace AI.")

    formal_terms = re.compile(
        r"\b(?:compliance|compliant|comply|complies|complied|"
        r"certified|certification|homologated|homologation)\b",
        re.IGNORECASE,
    )

    formal_verdict = re.compile(
        r"\b(?:meets?|met|fails?|failed|passes?|passed|"
        r"satisfies|satisfy|violates?)\b"
        r"[^.!?\n]{0,100}"
        r"\b(?:Euro\s*NCAP|UNECE|ISO\s*\d+|"
        r"(?:official|regulatory|protocol)\s+"
        r"(?:requirements|criteria))\b",
        re.IGNORECASE,
    )

    def unsafe(text):

        if text.strip() == limitation:
            return False

        external_threshold = (
            re.search(
                r"\b(?:Euro\s*NCAP|UNECE|ISO\s*\d+)\b",
                text,
                re.IGNORECASE,
            )
            and re.search(
                r"\b(?:tolerances?|thresholds?)\b",
                text,
                re.IGNORECASE,
            )
        )

        return bool(
            formal_terms.search(text)
            or formal_verdict.search(text)
            or external_threshold
        )

    updates = {}
    removed = False

    for field in (
        "confirmed_findings",
        "relevant_requirements",
        "possible_causes",
        "recommended_checks",
    ):
        items = getattr(report, field)

        kept = [
            item for item in items
            if not unsafe(item.text)
        ]

        updates[field] = kept
        removed |= len(kept) != len(items)

    if unsafe(report.summary.text):

        findings = updates["confirmed_findings"]

        updates["summary"] = (
            findings[0]
            if findings
            else report.summary.model_copy(
                update={
                    "text": (
                        "The assessment summary was withheld. "
                        "Review the remaining evidence and limitations."
                    )
                }
            )
        )

        removed = True

    limitations = [
        text for text in report.limitations
        if not unsafe(text)
    ]

    removed |= len(limitations) != len(report.limitations)

    if removed and limitation not in limitations:
        limitations.append(limitation)

    updates["limitations"] = limitations

    return report.model_copy(update=updates)

# structured report generation
def generate_structured_report(llm, query: str, evidence, context=None):

    catalog = build_evidence_catalog(evidence)

    # internal API identifiers are excluded from the prompt.
    report_evidence = [
        {
            key: value
            for key, value in record.items()
            if key != "tool_call_id"
        }
        for record in catalog
    ]
    # using built in LangChain method 'with_structured_output()' that configures specified schema
    # method="json_schema" : openAI's native structured output capability
    structured_llm = llm.with_structured_output(InvestigationReport, method="json_schema", strict=True)

    payload = {
        "query": query,
        "evidence": report_evidence,
        "context": context or {},
    }
    # following will return validated 'InvestigationReport' objcet
    # then model_dump() will convert the pydantic object into dictionary so that it can be stored in LangGraph state and serialize as JSON
    messages = [
        SystemMessage(content=STRUCTURED_REPORT_PROMPT),
        HumanMessage(content=json.dumps( payload, indent=2, default=str)),
    ]

    for attempt in range(1, 3):

        report = structured_llm.invoke(messages)

        if not isinstance(report, InvestigationReport):
            raise RuntimeError("Structured report generation failed.")

        try:
            report = enforce_formal_assessment_scope(report)
            validate_evidence_references(report, catalog)
            
        # The correction step runs only when evidence reference validation fails. It never allows an invalid report to pass.
        except ValueError as exc:

            if attempt == 2:
                raise RuntimeError(f"Report validation failed after one correction: {exc}") from exc

            messages.append(
                HumanMessage(content=json.dumps({"previous_report": report.model_dump( mode="json"),
                    "validation_error": str(exc),
                    "instruction": (
                        "Correct using only the supplied evidence."
                        "Remove unsupported claims or describe "
                        "missing evidence in limitations. "
                        "Do not invent references."
                    ),
                }))
            )

        else:

            return {
                "query": query,
                "report": report.model_dump(mode="json"),
                "evidence": catalog,
                "report_generation_attempts": attempt,
            }

# generating a human readable report
# markdown report is generated deterministically from the structured report, so don't need another LLM call to format it
def render_markdown(report_bundle):

    # model_validate() is a built in class method of Pydantic's BaseModel and can access it after inheriting
    report = InvestigationReport.model_validate(report_bundle["report"])

    def format_item(item):

        refs = ", ".join(item.evidence_refs)

        if refs:
            return f"{item.text} [{refs}]"

        return item.text

    lines = [
        "# ADAS Software Investigation Report",
        "\n## Investigation Summary",
        format_item(report.summary),
    ]

    sections = [
        ("Confirmed Engineering Findings", report.confirmed_findings),

        ("Relevant Requirements and Knowledge", report.relevant_requirements),

        ("Possible Root Causes", report.possible_causes),

        ("Recommended Further Investigations", report.recommended_checks),
    ]

    for title, items in sections:

        lines.append(f"\n## {title}")

        if not items:
            lines.append("No relevant findings available.")

        for item in items:
            lines.append(f"- {format_item(item)}")

    lines.append("\n## Evidence Limitations")

    for limitation in report.limitations:
        lines.append(f"- {limitation}")

    lines.append("\n## Evidence References")

    for record in report_bundle["evidence"]:

        arguments = ", ".join(
            f"{key}={value}"
            for key, value in record["arguments"].items()
        )

        lines.append(
            f"- [{record['reference']}] "
            f"{record['tool']} ({arguments}) "
            f"— {record['status']}"
        )

    return "\n".join(lines)


# saving report and persistence
def save_report(report_bundle, output_dir):

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    report_id = uuid4().hex

    json_path = output_dir / f"{report_id}.json"
    markdown_path = output_dir / f"{report_id}.md"

    json_path.write_text(
        json.dumps(report_bundle, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )

    markdown_path.write_text(render_markdown(report_bundle), encoding="utf-8")

    return json_path, markdown_path