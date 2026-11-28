from invoice_agent.llm.reader import TokenUsage


def test_token_usage_adds_up_across_calls() -> None:
    assert TokenUsage(1000, 200) + TokenUsage(500, 50) == TokenUsage(1500, 250)
