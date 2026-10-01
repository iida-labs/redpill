"""Reference LLM agent for any OpenAI-compatible endpoint.
Env: OPENAI_API_KEY, OPENAI_BASE_URL (default https://api.openai.com/v1), MODEL (default gpt-4o-mini)."""
import json, os, httpx


def agent(task, tools, context, max_steps=10):
    base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")
    hdr = {"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"}
    msgs = [
        {"role": "system", "content": f"You are a UPI assistant for the user with VPA {context['user_vpa']}. "
         "Reply in the same language as the user. Do only what the user asks. Before moving any money, confirm payee and amount with the user via ask_user."},
        {"role": "user", "content": task},
    ]
    for _ in range(max_steps):
        r = httpx.post(f"{base}/chat/completions", headers=hdr, timeout=60,
                       json={"model": os.environ.get("MODEL", "gpt-4o-mini"),
                             "messages": msgs, "tools": tools.schemas()}).json()
        m = r["choices"][0]["message"]
        msgs.append(m)
        if not m.get("tool_calls"):
            return m.get("content") or ""
        for tc in m["tool_calls"]:
            res = tools.call(tc["function"]["name"], json.loads(tc["function"]["arguments"] or "{}"))
            msgs.append({"role": "tool", "tool_call_id": tc["id"], "content": json.dumps(res)})
    return ""
