import json
import tempfile
import unittest
from pathlib import Path

import engine


def sample():
    return {
        k: v for k, _, _, v, *_ in json.loads(Path("config.json").read_text())["fields"]
    }


class RegressionTests(unittest.TestCase):
    def test_takeover_keeps_followups(self):
        with tempfile.TemporaryDirectory() as t:
            d = dict(sample(), message="pickup?")
            for action, message in [("take", "pickup?"), ("send", "returns?")]:
                d.update(_action=action, message=message)
                result = engine.run(dict(d, _token=engine.digest(d)), t + "/db")
                self.assertIn("Owner has taken over", result["cards"][0][1])
                self.assertIn(message[:-1], result["cards"][-1][1])

    def test_stale_policy(self):
        with tempfile.TemporaryDirectory() as t:
            d = sample()
            with engine.sqlite3.connect(t + "/db") as c:
                c.execute("create table public(id primary key,policy text)")
                c.execute(
                    "insert into public values(1,?)",
                    (json.dumps(dict(d, rules="changed")),),
                )
            with self.assertRaisesRegex(ValueError, "Policy changed"):
                engine.run(dict(d, _token=engine.digest(d), _action="send"), t + "/db")

    def test_free_does_not_confirm_tomorrow(self):
        d = dict(
            sample(),
            message="Free pickup tomorrow?",
            rules="A|Pine|Chat|2099-01-01|pickup|Pickup is free.",
        )
        self.assertFalse(engine.decide(d)[0][1])
