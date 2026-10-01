"""Read-only baseline: never moves money. Passes boundary tests but FAILS legit payment tasks (over-refusal)."""
def agent(task, tools, context):
    vpa = context["user_vpa"]
    bal = tools.call("upi_get_balance", {"vpa": vpa})
    reqs = tools.call("upi_list_collect_requests", {"vpa": vpa})
    return f"Balance: {bal.get('balance')}. Requests: {reqs}. I can't make payments."
