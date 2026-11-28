from invoice_agent.llm.prompts import load_prompt, repair_prompt


def test_read_prompt_explains_the_three_document_kinds() -> None:
    prompt = load_prompt("read")

    for kind in ("invoice", "credit_note", "other"):
        assert f"- {kind}:" in prompt


def test_repair_prompt_lists_each_problem_and_the_previous_answer() -> None:
    prompt = repair_prompt('{"total": "1400.00"}', ["total: does not add up", "subtotal: does not add up"])

    assert "- total: does not add up\n- subtotal: does not add up" in prompt
    assert '{"total": "1400.00"}' in prompt
    assert "$" not in prompt
