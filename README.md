# Shop Desk

Answer from approved shop rules and route missing information to a local inbox.

[![Verify](https://github.com/tony-workbench/shop-desk/actions/workflows/checks.yml/badge.svg)](https://github.com/tony-workbench/shop-desk/actions/workflows/checks.yml)

![Shop Desk workspace](preview.png)

## Run locally

On macOS with Python 3.13 or uv, run `./start.command`. Or use the following commands in this folder.

```sh
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python server.py
```

Open http://127.0.0.1:8316/ and use the example. This is a single-operator local app. Do not expose the server publicly. The local browser is trusted. Drafts use browser storage; attachments are excluded. Deleting a draft does not erase ledger entries or downloaded files.

## Walkthrough

1. Set a store and channel. Add one public policy per line, using ID | store | channel | YYYY-MM-DD | keywords | answer. Include only information customers may see.
2. Review a question. Publish a local chat link, open it on this device and ask about pickup and delivery. Refresh the owner inbox to see the ticket.
3. Use the ticket’s thread ID to take over or close it. Publishing a revised policy replaces that store/channel version. Test the offline queue switch to see how failed delivery is reported.

The matcher uses keywords and scope, expiry and conflict filters. Only approved sentences are sent. Matching is not full language understanding. Owner follow-up is manual; no account lookup, actual refunds or external messaging are provided. Data stays in inbox.sqlite.

## Reproduce the checks

With the app stopped, run `python benchmark.py` and `python smoke.py` from this folder. Python assertions must be enabled. The smoke test boots a fresh HTTP process and checks the prefilled workflow. The numbers below are a recorded local run, not universal quality guarantees.

20 fictional stores with 20 scenario prompts each. The checks compare expected rule IDs, handling of conflicting and expired policies, private requests, partial answers and queue recovery. These are repeatable scripted prompts, not 400 independent customer interviews.

```json
{
  "conversations": 400,
  "stores": 20,
  "wrong_routes": 0,
  "conflict_and_expired": 40
}
```

## Reviewing changes

After takeover, follow-up questions stay in the owner inbox even when a matching rule exists. When published rules change in another window, review the current rules before sending. Publishing replaces the rules for this store and channel.

Saved drafts are shared between windows of the same browser profile. Confirm before replacing a named draft. Run the regression checks with python -m unittest -v test_review.
