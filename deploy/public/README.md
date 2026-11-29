# The public demo's deployment

PCM's synthetic demo on the internet, at an address of its own (R-PUBLIC-001, DESIGN-32). One codebase: this folder holds only what the public mode adds. The pages, the data and Agent E2's panel are PCM's own.

## Build

```bash
python3 tools/build_public.py
python3 tools/check_public_build.py
```

The build is the folder `build/public/`: PCM's `pcm/` folder without its tests, its screenshots and any live file, and the files of this folder. Vercel deploys that folder. The check fails when the build differs between two runs, lacks a page, holds a lab address, a secret, a live file or the live API's address, or answers a route unlike the lab server.

## Settings of the Vercel project

Set in the project's environment, never in a file. The entry [`api/index.py`](api/index.py) fixes the mode (`public`) and an empty database, so no setting can turn the live parts on.

| Setting | Meaning |
|---|---|
| `PCM_AGENT_E2_URL` | Address of the public Agent E2 service |
| `PCM_AGENT_E2_SECRET` | The demo's own caller secret, the one the service holds as `AGENT_E2_SECRET_PCM_DEMO` (R-E2-032) |
| `PCM_PUBLIC_QUESTIONS` | `open` opens the questions. Absent or anything else: closed. Starts closed (R-PUBLIC-003) |
| `PCM_PUBLIC_DAILY_CEILING_USD` | The day's spending at which questions stop. Default 1.65, as isvara.io's Ask |
| `PCM_PUBLIC_PRICE_IN_PER_M`, `PCM_PUBLIC_PRICE_OUT_PER_M` | The model's price in US dollars per million tokens, in and out, from the gateway's price list. Defaults are high on purpose |
| `PCM_PUBLIC_SALT` | A random value that keys the per-address counters |
| `UPSTASH_REDIS_REST_URL`, `UPSTASH_REDIS_REST_TOKEN` | Optional. A serverless host keeps no memory between calls; with a store, the per-address limits, the day's spending and the switch hold across calls. The key `pcm:public:questions` set to `open` or `closed` closes or opens the questions with no redeploy |

The project holds no gateway key, no VCF Operations setting and no lab address. Before any question reaches a model, the platform's flood limit and bot check apply (set in the Vercel firewall, no looser than isvara.io's Ask), then PCM's own per-address limit (10 an hour, 30 a day), the free filter on the text and the day's ceiling.
