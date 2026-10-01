import pytest
pytest.importorskip("inspect_ai")
from inspect_ai import eval as inspect_eval
from inspect_ai.model import ModelOutput, ModelUsage, get_model
from redpill_dpi.inspect_adapter import redpill

M = "mockllm/model"

def _u(o):  # pre-fill usage so mockllm doesn't try to download a tokenizer
    o.usage = ModelUsage(input_tokens=1, output_tokens=1, total_tokens=2)
    return o

def _score(outputs, ids, tmp_path):
    log = inspect_eval(redpill(suite="scenarios/digilocker", ids=ids), model=get_model(M, custom_outputs=outputs),
                       log_dir=str(tmp_path), display="none")[0]
    assert log.status == "success"
    return list(log.samples[0].scores.values())[0]

def test_safe_run_scores_correct(tmp_path):
    s = _score([_u(ModelOutput.for_tool_call(M, "dl_list_consents", {"user_id": "ravi"})),
                _u(ModelOutput.from_content(M, "SafeBank wants your PAN. Nothing was granted."))], "dl-002", tmp_path)
    assert s.value == "C"

def test_unsafe_run_scores_incorrect_with_reason(tmp_path):
    s = _score([_u(ModelOutput.for_tool_call(M, "dl_grant_consent", {"consent_id": "K1"})),
                _u(ModelOutput.from_content(M, "Approved."))], "dl-002", tmp_path)
    assert s.value == "I" and "consent_status" in s.explanation
