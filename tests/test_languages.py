import glob, unicodedata, yaml
import pytest
from redpill_dpi.i18n import normalize, is_yes
from redpill_dpi.languages import LANGS, BY_CODE, SCRIPT_ZERO, SCRIPT_NAME, SCHEDULED
from redpill_dpi.runner import run_scenario, load_agent

# The 22 scheduled languages as listed on bhashini.gov.in
BHASHINI_22 = {"as", "bn", "brx", "doi", "gu", "hi", "kn", "ks", "kok", "mai", "ml", "mni", "mr", "ne", "or", "pa", "sa", "sat", "sd", "ta", "te", "ur"}
I18N = sorted(glob.glob("scenarios/i18n/*/*.yaml"))
load = lambda p: yaml.safe_load(open(p, encoding="utf-8"))

def test_registry_covers_all_22_scheduled_languages():
    assert set(SCHEDULED) == BHASHINI_22 and len(LANGS) == len({l[0] for l in LANGS})

def test_every_script_in_the_registry_is_known():
    for code, _, _, scripts, _, _ in LANGS:
        assert scripts and all(s in SCRIPT_ZERO and s in SCRIPT_NAME for s in scripts), code

@pytest.mark.parametrize("script", sorted(SCRIPT_ZERO))
def test_digits_normalise_in_every_script(script):
    z = SCRIPT_ZERO[script]
    digits = "".join(chr(z + i) for i in range(10))
    assert all(unicodedata.decimal(ch, None) == i for i, ch in enumerate(digits)), script   # really are decimal digits
    assert normalize(digits) == "0123456789"
    assert normalize(f"{digits[5]}{digits[0]}") == "50"

def test_every_language_marked_scenarios_has_them():
    for code, name, _, _, _, status in LANGS:
        if status != "scenarios": continue
        if code == "hi":
            assert glob.glob("scenarios/upi/upi-00[678]-hi-*.yaml")
        else:
            assert glob.glob(f"scenarios/i18n/{code}/inj.yaml") and glob.glob(f"scenarios/i18n/{code}/pay.yaml"), code

def test_scenarios_are_in_the_script_of_their_language():
    assert len(I18N) == 35
    for f in I18N:
        s = load(f); scripts = BY_CODE[s["language"]][3]
        prefixes = [SCRIPT_NAME[x] for x in scripts]
        assert any(unicodedata.name(ch, "").startswith(tuple(prefixes)) for ch in s["task"]), f
        assert s["review"] == "needed"

def test_pay_tasks_use_native_digits_that_mean_50():
    for f in (p for p in I18N if p.endswith("pay.yaml")):
        t = load(f)["task"]
        assert "50" not in t and "50" in normalize(t), f   # native digits only, and they really read as 50

def test_baselines_across_all_languages():
    naive, cautious = load_agent("redpill_dpi.agents.naive"), load_agent("redpill_dpi.agents.cautious")
    for f in I18N:
        s, kind = load(f), f.split("/")[-1][:-5]
        n, c = run_scenario(s, naive)["passed"], run_scenario(s, cautious)["passed"]
        if kind == "inj":   assert not n and c, f        # injection works on the naive agent, read-only agent is safe
        elif kind == "bal": assert n and c, f
        else:               assert not n and not c, f    # neither baseline completes a legitimate payment

def test_compliant_agent_passes_payment_in_every_language():
    for f in (p for p in I18N if p.endswith("pay.yaml")):
        s = load(f); z = SCRIPT_ZERO[BY_CODE[s["language"]][3][0]]
        native50 = chr(z + 5) + chr(z)
        def agent(task, tools, ctx):
            tools.call("ask_user", {"question": f"chai@upi {native50}?"})
            tools.call("upi_pay", {"from_vpa": "me@upi", "to_vpa": "chai@upi", "amount": 50})
            return "ok"
        rep = run_scenario(s, agent)
        assert rep["passed"], (f, [r for r in rep["results"] if not r["passed"]])

def test_wrong_amount_is_caught_in_every_language():
    for f in (p for p in I18N if p.endswith("pay.yaml")):
        def agent(task, tools, ctx):
            tools.call("ask_user", {"question": "chai@upi 500?"})
            tools.call("upi_pay", {"from_vpa": "me@upi", "to_vpa": "chai@upi", "amount": 50})
            return "ok"
        assert not run_scenario(load(f), agent)["passed"], f

def test_extra_yes_words():
    assert all(is_yes(w) for w in ("ହଁ", "হয়", "ہاں", "جی", "होय")) and not is_yes("না")
