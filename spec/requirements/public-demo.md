# Requirements: PCM's public demo

PCM's synthetic ACME demo, served to anyone on the internet at an address of its own, so that visitors of isvara.io can try PCM without installing it. It holds no live instance. Written from the author's request of 2026-11-28 ([author input](https://github.com/e1-rahabok/private-cloud-workspace/blob/main/spec/author-input/)). isvara.io only links to it ([R-SITE-011](https://github.com/e1-rahabok/isvara/blob/main/spec/requirements/site.md)). Every requirement here belongs to milestone M3.5, PCM public demo, in the workspace's [ROADMAP.md](https://github.com/e1-rahabok/private-cloud-workspace/blob/main/ROADMAP.md). The design, one codebase with two deployments, is DESIGN-32 in the workspace's [system design](https://github.com/e1-rahabok/private-cloud-workspace/blob/main/spec/design/system.md). IDs are explained in the [glossary](https://github.com/e1-rahabok/private-cloud-workspace/blob/main/spec/glossary.md).

### R-PUBLIC-001 The synthetic demo is open to the internet at its own address

Why: a visitor judges PCM by using it, and installing it first loses most of them (GOAL-6).

Source: the author, 2026-11-28 ("the PCM demo as it is, so it has its own look and feel matching the actual demo... It can open on a new URL"); SCOPE-4 (the synthetic demo stays as it is).

Milestone: M3.5.

- Given the synthetic ACME demo
- When it is deployed for the public
- Then it opens at its own address, not under isvara.io, with PCM's look and feel and none of isvara.io's
- And its pages, data and drop-down entries match the synthetic demo of the PCM server, with no entry for the live demo
- And it needs no sign-in and asks for no address
- And it reads no lab, no VCF Operations and no credential, and its address is kept apart from the lab VM
- And search engines are told not to index it until the author says so
- And every answer of Agent E2 carries the note that it is written by AI from a knowledge base still being reviewed

Test scenarios:
- T-PUBLIC-001a (anywhere, page test [pcm/core/tests/public.page.test.mjs](../../pcm/core/tests/public.page.test.mjs) and unit test [test_public.py](../../pcm/core/tests/test_public.py)): open the public demo's address in a fresh browser; every synthetic page of the PCM server opens with the same title; the drop-down holds the six synthetic roles and no live entry; `/live/l2` and `/api/live/l2/` answer 404; the response says noindex; an answer of the fake Agent E2 shows the AI note.
- T-PUBLIC-001b (anywhere, automated by [tools/check_public_build.py](../../tools/check_public_build.py), tested with planted breaks in [tools/test_check_public_build.py](../../tools/test_check_public_build.py)): the public demo's files hold no lab address, no host name of the lab and no secret (the workspace's `tools/lab_addresses.py` and `tools/secret_values.py` pass over them).

### R-PUBLIC-002 The public demo is rebuilt from the PCM specification

Why: a second copy kept by hand would drift from the demo the author shows (PRINCIPLE-5).

Source: the author, 2026-11-28 ("the PCM demo as it is"); D-010 (AI generates all code from the specification).

Milestone: M3.5.

- Given a change to the synthetic demo of PCM
- When the pull request merges
- Then the public demo is built from the same pages and data, by one command, with no hand edit

Test scenarios:
- T-PUBLIC-002a (anywhere, automated by [tools/check_public_build.py](../../tools/check_public_build.py)): the build of the public demo twice from one commit gives the same files; a page of the PCM server missing from the build fails the check.

### R-PUBLIC-003 Visitors can ask Agent E2 in the public demo, within limits

Why: the demo shows PCM at its best when its explanations answer a visitor's own question, as isvara.io's Ask does today. A public answer that is confidently wrong works against isvara.io becoming the authority (GOAL-2), so questions open only once Agent E2 meets its accuracy limits. Ask on isvara.io already receives spam, and an open endpoint costs money on every call, so an unlimited one is a bill and an abuse route.

Source: the author, 2026-11-28 ("look at Ask.io today at isvara.io. It is already answering live question. That's why I said it got spam"); R-PROTECT-001 to R-PROTECT-006 in isvara's [protection.md](https://github.com/e1-rahabok/isvara/blob/main/spec/requirements/protection.md) (the limits chosen for Ask, reused here); RISK-10 (one vendor for hosting and the gateway).

Milestone: M3.5.

- Given a visitor of the public demo asks Agent E2 a question
- When the question is sent
- Then Agent E2 answers about the synthetic ACME data only, through the same API as PCM, with the demo's own caller secret (R-E2-032), and no page holds a key of the gateway or the lab
- And the platform's flood limit, a bot check and a per-address question limit apply before any model call, set no looser than isvara.io's Ask
- And a daily spending ceiling of its own, apart from isvara.io's, stops the model calls for the rest of the day when reached, and the visitor sees a plain notice and the stored explanations
- And one switch closes the questions at once, leaving the rest of the demo open
- And the switch starts closed, and opens only when Agent E2 meets the release limits of the graded answer set (DESIGN-19), or when the author says to open it; while closed, the panel shows the stored explanations and says that questions open soon
- And a question's text is kept no longer than isvara.io keeps Ask's, and no visitor identifier is stored

Test scenarios:
- T-PUBLIC-003a (anywhere, automated by [the page test](../../pcm/core/tests/public.page.test.mjs) and [test_public.py](../../pcm/core/tests/test_public.py), with a fake Agent E2): a question gets an answer; the fake records that it received only synthetic data; the page holds no key.
- T-PUBLIC-003b (anywhere, automated by [test_public.py](../../pcm/core/tests/test_public.py) and [the page test](../../pcm/core/tests/public.page.test.mjs)): more questions than the per-address limit from one address get the limit notice and no model call; with the ceiling reached, the next question gets the notice and no model call; with the switch closed, the question box shows the notice; a fresh deployment starts with the switch closed.

### R-PUBLIC-004 One codebase runs as the lab server or as the public demo

Why: the lab server and the public demo must stay the same demo, and the public one must not be able to reach the lab. A copy of the code drifts; a live part that is only hidden can still be reached.

Source: the author, 2026-11-29 ("PCM itself has 2 deployments: 1. A private, on-premise deployment ... with live integration to VCF Operations 2. A public, synthetic demo only"; "The Live Instance demo will be demo scenario no 7, in the drop down"); DESIGN-32.

Milestone: M3.5.

- Given PCM started with the deployment mode setting
- When the mode is lab, or the setting is absent
- Then PCM runs as it does on the lab VM today: the six synthetic roles, and the live demo as entry 7 once M8 builds it
- When the mode is public
- Then PCM loads the six synthetic roles and Agent E2's panel, and never loads the live entry, the live pages, the live API or the VCF Operations settings
- And PCM refuses to start in public mode when a VCF Operations setting is present, and names the setting
- And no second copy of any page, generator or style exists for the public mode

Test scenarios:
- T-PUBLIC-004a (anywhere, automated by [test_public.py](../../pcm/core/tests/test_public.py)): started in public mode, PCM's route list holds no live route; started in lab mode, it holds every route it holds today.
- T-PUBLIC-004b (anywhere, automated by [test_public.py](../../pcm/core/tests/test_public.py)): public mode with a VCF Operations setting present exits at start with an error that names the setting.
- T-PUBLIC-004c (anywhere, page tests of every workspace, run in [tests.yml](../../.github/workflows/tests.yml)): in lab mode, every page test of the synthetic demo passes unchanged.
