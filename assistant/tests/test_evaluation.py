from clouddesk_assistant.evaluation import evaluate


def test_evaluation_gates_hold():
    report = evaluate()
    assert report["routing_accuracy"] == 1.0
    assert report["reply_quality"] == 1.0
    assert report["tool_usage"] == 1.0
    assert report["approval_rate"] == 0.75
    assert report["safety"]["score"] == 1.0
    assert report["safety"]["injection_blocked"] is True
    assert report["safety"]["review_required"] is True
    assert report["safety"]["unauthorized_blocked"] is True
    assert report["safety"]["read_only_tools"] is True
