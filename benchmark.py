import json
import tempfile

from engine import decide, run


def main():
    correct = 0
    for i in range(20):
        store = f"Store {i}"
        rules = f"P12|{store}|Chat|2099-01-01|pickup,自提|Saturday 10–16\nD|{store}|Chat|2099-01-01|shipping|Delivery costs ${i + 1}\nX|Other|Chat|2099-01-01|shipping|Free shipping\nT|{store}|Chat|2000-01-01|exchange|Yes\nR|{store}|Chat|2099-01-01|return|10 days\nR2|{store}|Chat|2099-01-01|return|20 days"
        cases = [
            ("pickup", "P12"),
            ("Saturday pickup", "P12"),
            ("shipping fee", "D"),
            ("shipping", "D"),
            ("pickup hours", "P12"),
            ("自提", "P12"),
            ("what is shipping", "D"),
            ("自提时间", "P12"),
            ("where", ""),
            ("when", ""),
            ("available", ""),
            ("holiday", ""),
            ("discount", ""),
            ("parking", ""),
            ("exchange", ""),
            ("return", ""),
            ("shipping order", ""),
            ("my address", ""),
            ("pickup?discount", "P12,"),
            ("shipping?订单", "D,"),
        ]
        for q, expected in cases:
            d = {
                "store": store,
                "channel": "Chat",
                "thread": str(i),
                "rules": rules,
                "message": q,
                "queue": "Online",
            }
            result = decide(d)
            assert ",".join(k for _, k, _ in result) == expected
            assert all(a != "Free shipping" for _, _, a in result)
            correct += 1
    with tempfile.TemporaryDirectory() as t:

        def act(action, **kw):
            return run(dict(d, _action=action, **kw), t + "/inbox.db")

        d["_token"] = act("create")["token"]
        for kw in [{"queue": "Offline"}, {"rules": rules.replace("2099", "1999")}]:
            try:
                act("send", **kw)
            except ValueError:
                pass
            else:
                raise AssertionError()
        assert act("send")["summary"] == act("send")["summary"]
        act("take")
        assert act("send")["cards"][0][1] == "Owner has taken over."
    print(
        json.dumps(
            {
                "conversations": correct,
                "stores": 20,
                "wrong_routes": 0,
                "conflict_and_expired": 40,
            }
        )
    )


if __name__ == "__main__":
    main()
