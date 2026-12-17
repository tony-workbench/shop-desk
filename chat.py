"""Store public policies separately from the operator's private inbox."""

import hashlib
import json
import sqlite3

import engine
from fastapi import HTTPException
from fastapi.responses import HTMLResponse


def publish(d):
    if engine.digest(d) != d.get("_token"):
        raise ValueError("Review this version first")
    data = {k: d[k] for k in ["store", "channel", "rules"]}
    with sqlite3.connect("inbox.sqlite") as c:
        c.execute("CREATE TABLE IF NOT EXISTS public(id PRIMARY KEY,policy TEXT)")
        key = hashlib.sha256(
            json.dumps([data["store"], data["channel"]]).encode()
        ).hexdigest()[:24]
        c.execute("INSERT OR REPLACE INTO public VALUES(?,?)", (key, json.dumps(data)))
    return key


def routes(app):
    @app.get("/chat")
    def page():
        return HTMLResponse("""<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1"><title>Shop chat</title><main style="font:18px system-ui;margin:10vh auto;max-width:520px"><h1>Ask the shop</h1><section aria-live="polite"></section><form><input aria-label="Your question" required maxlength="600" placeholder="Ask a question" style="font:inherit;padding:10px"> <button>Ask</button></form></main>
  <script>const id=location.hash.slice(1),thread=crypto.randomUUID();document.querySelector('form').onsubmit=async e=>{e.preventDefault();const input=document.querySelector('input'),q=input.value;input.value='';const p=document.createElement('p');p.style.whiteSpace='pre-line';p.textContent=q+' …';document.querySelector('section').append(p);const r=await fetch('/question',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id,thread,q})});const res=await r.json();p.textContent=q+'\\n'+(res.detail||res.reply)}</script>""")

    @app.post("/question")
    def question(body: dict):
        with sqlite3.connect("inbox.sqlite") as c:
            row = c.execute(
                "SELECT policy FROM public WHERE id=?", (body.get("id"),)
            ).fetchone()
        if not row:
            raise HTTPException(404, "This store is unavailable.")
        d = json.loads(row[0])
        d.update(
            thread="guest-" + str(body.get("thread", ""))[:40],
            message=str(body.get("q", ""))[:600],
            queue="Online",
        )
        try:
            r = engine.run(
                dict(d, _action="send", _token=engine.digest(d)), expected_policy=row[0]
            )
            return {"reply": r["cards"][0][1]}
        except ValueError:
            raise HTTPException(
                409, "Please try again. The shop may have updated its policy."
            ) from None
