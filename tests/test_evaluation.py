from autotraceai.ai.evaluation import ClaimAssessment, CriterionAssessment, EvaluationJudgment, calculate_scores

def test_calculate_scores():

    judgment = EvaluationJudgment(
        claims=[
            ClaimAssessment(claim="A regression occurred.", accuracy="correct", grounded=True, reason="Supported by release comparison."),
            ClaimAssessment(claim="Radar timeout caused the failure.", accuracy="unverifiable", grounded=False, reason="Causation is unconfirmed.")
        ],
        criteria=[
            CriterionAssessment(criterion_id=1, status="met", reason="Verdict correctly reported."),
            CriterionAssessment(criterion_id=2, status="partial", reason="Diagnostic analysis incomplete.")
        ],
    )

    scores = calculate_scores(judgment)

    assert scores["factual_accuracy"] == 100.0
    assert scores["evidence_grounding"] == 50.0
    assert scores["completeness"] == 75.0
    assert scores["hallucination_indicator"] == 50.0