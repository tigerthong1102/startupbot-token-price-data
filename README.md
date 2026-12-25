# StartupBot token price data

A read-only monitor and reproducible data collector behind the [StartupBot AI Token Prices preview](https://startupbot.ai/en/token-prices/). It compares **USD per million uncached input and generated output text tokens** for a specific model on a specific route. It is not billing software and cannot make model calls.

## What runs
A lightweight HTTP HEAD probe is configured at minute 37 each hour for three exact public inputs. The full rights/data check runs at 04:37 UTC daily, on manual verification, and during four specifically scheduled optional slots per day (01, 07, 13 and 19 UTC) if a validator changed. These are scheduled slots, not a promise about actual execution time or a hard cap including human-requested reruns. A delayed runner retains its original slot; an unknown event makes no requests. Daily/manual checks do not depend on a HEAD response. Conditional validation uses no response body on an unchanged source and no authenticated GitHub REST requests. A full rights check uses nine GitHub REST metadata GETs (three exact approved public repositories: identity, default branch commit, and the resulting immutable tree) plus directly licensed input files. Trusted runs use only the job’s built-in expiring contents:read GitHub token for those nine paths; fork PRs and manual local runs default to anonymous. The token is never sent to a source/vendor, raw file, model API, or redirect. There is no account token, mid-denial credential switch or automated retry. A quota denial stops the run.

A changed validator is not a price change; a delayed check does not refresh an accepted price. The pilot has no trusted price writer yet, so the saved comparison baseline changes only through reviewed source changes. Once a verified production checkpoint exists, it can supply fresh validators without relaxing the rights gate. Standard public Linux runners only: no external account tokens, AI calls, billing services, Cloudflare resources or artifact storage. Results contain source hashes and counts, not an account's usage. Schedules can be delayed or paused by GitHub.

**The source monitor does not publish or deploy prices.** The website remains a dated snapshot until a separate protected, signed publication pipeline is verified. This repository deliberately has no production release credentials. The versioned API field names in locally generated examples describe the future publication contract, not a currently live stable global endpoint.

## What the numbers mean
Cloudflare Workers AI quotes are checked against its published price table. Other eligible route-model offers may carry clearly marked community reference rates or no comparable verified quote. Dynamic routing, per-request costs, account plans, input/output tiers, local inference and non-token modalities must not be mistaken for a flat token rate. Model names and access routes are distinct. Do not use these lists as an invoice or evidence of account entitlement.

Source changes are allowed only inside three independently reviewed boundaries. Suspicious schema or price changes, abrupt coverage loss, changed source terms, or missing provenance produce a failed check, not a fabricated zero or a delisting RSS alert. For history-bearing runs a routine official price change must be seen on separate observations before being accepted. Initial checkouts cannot manufacture historical events.

## Reproduce
Use a recent Node.js 22+ and Python 3.11+. No additional package installs.

```sh
python3 -m unittest discover -s operator -p 'test_*.py'
node --test tests/*.test.mjs
install -d -m 0700 private
python3 operator/source_rights_gate.py capture --output private/source-rights-receipt.json
node scripts/build.mjs --bootstrap
python3 operator/source_rights_gate.py check --receipt private/source-rights-receipt.json --collector-state private/state.json --manifest site-manifest.json
node scripts/release-gates.mjs
```

The checkout stores raw inputs only in ignored working directories. Do not commit, redistribute or attach raw inputs. See [attribution and scope](ATTRIBUTION.md). Human-review changes to code, input set and source rights before production use.
