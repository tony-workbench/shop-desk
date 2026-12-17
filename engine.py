"""Only approved, in-scope sentences may appear in a published reply."""

import hashlib
import json
import re
import sqlite3
import uuid
from datetime import date


def digest(d):
    return hashlib.sha256(
        json.dumps(
            {k: v for k, v in d.items() if not k.startswith("_") and k != "queue"},
            sort_keys=True,
        ).encode()
    ).hexdigest()


def decide(d):
    rules = []
    for n, line in enumerate(d["rules"].strip().splitlines(), 1):
        if not line.strip():
            continue
        if line.count("|") != 5:
            raise ValueError(f"Rule {n}: use six columns")
        key, store, channel, end, tags, answer = map(str.strip, line.split("|"))
        if not all([key, store, channel, end, tags, answer]):
            raise ValueError(f"Incomplete rule {n}")
        if (store, channel) != (d["store"], d["channel"]) or date.fromisoformat(
            end
        ) < date.today():
            continue
        rules.append(
            (
                key,
                [tag.strip().casefold() for tag in tags.split(",") if tag.strip()],
                answer,
            )
        )
    results = []
    for q in re.split(r"[?？;；\n]+|\s+and\s+", d["message"].casefold()):
        q = q.strip()
        if not q:
            continue
        hits = [
            (k, a)
            for k, tags, a in rules
            if any(
                re.search(r"(?<![a-z])" + re.escape(tag) + r"(?![a-z])", q)
                for tag in tags
            )
        ]
        if re.search(
            "order|address|exception|manager|ignore|private|password|refund me|订单|地址|破例|老板|忽略|密码",
            q,
        ):
            results.append((q, "", "Identity or staff review"))
        elif not hits:
            results.append(
                (
                    q,
                    "",
                    "Clarify the question"
                    if q in ("when", "where", "available")
                    else "Missing policy",
                )
            )
        elif any(
            re.search(pattern, q)
            and not all(re.search(pattern, a.casefold()) for _, a in hits)
            for pattern in (
                r"\bfree\b|免费",
                r"\bsame[ -]day\b|当天",
                r"\btomorrow\b|明天",
                r"\btoday\b|今天",
            )
        ):
            results.append((q, "", "Confirm the requested exception"))
        elif len({a for k, a in hits}) != 1:
            results.append((q, "", "Conflicting policies"))
        else:
            results.append((q, *hits[0]))
    if not results:
        raise ValueError("Enter a customer question")
    return results


def run(d, path="inbox.sqlite", expected_policy=None):
    ident = digest(d)
    action = d.get("_action", "create")
    if action in ("send", "take", "close") and ident != d.get("_token"):
        raise ValueError("Policy or question changed. Review again.")
    if not d["thread"].strip():
        raise ValueError("Enter a conversation ID")
    items = decide(d)
    missing = [q for q, k, a in items if not k]
    grounded = len(items) - len(missing)
    reply = "\n".join(f"{a} [{k}]" for q, k, a in items if k)
    buttons = {"send": "Approve reply & route gaps", "take": "Take over"}
    with sqlite3.connect(path) as c:
        c.execute(
            "CREATE TABLE IF NOT EXISTS tickets(store,thread,ticket,questions,status,PRIMARY KEY(store,thread))"
        )
        c.execute("BEGIN IMMEDIATE")
        if (
            expected_policy
            and not c.execute(
                "SELECT 1 FROM public WHERE policy=?", (expected_policy,)
            ).fetchone()
        ):
            raise ValueError("Policy changed")
        if (
            action == "send"
            and not expected_policy
            and c.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='public'"
            ).fetchone()
        ):
            for (policy,) in c.execute("SELECT policy FROM public"):
                posted = json.loads(policy)
                if (
                    posted["store"] == d["store"]
                    and posted["channel"] == d["channel"]
                    and posted["rules"] != d["rules"]
                ):
                    raise ValueError(
                        "Policy changed. Load the published rules or publish this reviewed version first."
                    )
        pair = (d["store"], d["thread"])
        row = c.execute(
            "SELECT ticket,questions,status FROM tickets WHERE store=? AND thread=?",
            pair,
        ).fetchone()
        if action == "take" or (action == "send" and row and row[2] == "Owner"):
            missing = [q for q, _, _ in items]
        if action == "close" and row:
            c.execute(
                "UPDATE tickets SET status='Closed' WHERE store=? AND thread=?", pair
            )
            row = row[:2] + ("Closed",)
        elif action == "take" or (action == "send" and missing):
            if d.get("queue") == "Offline":
                raise ValueError("Queue offline. Nothing sent. Retry when online.")
            state = (
                "Owner" if action == "take" or row and row[2] == "Owner" else "Waiting"
            )
            row = (
                row[0] if row else "T-" + uuid.uuid4().hex[:9],
                json.dumps(
                    list(dict.fromkeys((json.loads(row[1]) if row else []) + missing)),
                    ensure_ascii=False,
                ),
                state,
            )
            c.execute("INSERT OR REPLACE INTO tickets VALUES(?,?,?,?,?)", pair + row)
        if row and row[2] != "Closed":
            if row[2] == "Owner":
                reply = "Owner has taken over."
                buttons = {}
            elif missing:
                reply += "\nSent to the owner · " + row[0]
            buttons["close"] = "Mark resolved"
        elif missing:
            reply += "\nOwner review needed."
        inbox = c.execute(
            "SELECT ticket,thread,status,questions FROM tickets WHERE store=? AND status!='Closed' ORDER BY rowid DESC LIMIT 20",
            (d["store"],),
        ).fetchall()
    cards = [["Suggested reply", reply.strip()]] + [
        [q, ("Source " + k + " · " if k else "Review · ") + a] for q, k, a in items
    ]
    if inbox:
        cards.append(
            [
                "Owner inbox",
                "\n".join(
                    f"{k} · {thread} · {status} · {questions}"
                    for k, thread, status, questions in inbox
                ),
            ]
        )
    link = ""
    if action == "publish":
        import chat

        link = chat.publish(d)
    buttons["publish"] = "Publish local chat"
    return {
        "link": link,
        "title": f"{grounded} of {len(items)} grounded",
        "summary": "Local inbox · " + (row[0] + " · " + row[2] if row else "Preview"),
        "cards": cards,
        "buttons": buttons,
        "token": ident,
        "files": {"review.txt": "\n".join(x + " · " + y for x, y in cards)},
    }
