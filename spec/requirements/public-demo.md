# Requirements: PCM's public demo

PCM's synthetic ACME demo, served to anyone on the internet at an address of its own, so that visitors of isvara.io can try PCM without installing it. It holds no live instance. Written from the author's request of 2026-11-28 ([author input](https://github.com/e1-rahabok/private-cloud-workspace/blob/main/spec/author-input/)). isvara.io only links to it ([R-SITE-011](https://github.com/e1-rahabok/isvara/blob/main/requirements/site.md)). Every requirement here belongs to milestone M3.5, PCM public demo, in the workspace's [ROADMAP.md](https://github.com/e1-rahabok/private-cloud-workspace/blob/main/ROADMAP.md). The design, one codebase with two deployments, is DESIGN-32 in the workspace's [system design](https://github.com/e1-rahabok/private-cloud-workspace/blob/main/spec/design/system.md). IDs are explained in the [glossary](https://github.com/e1-rahabok/private-cloud-workspace/blob/main/spec/glossary.md).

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

Why: the demo shows PCM at its best when its explanations answer a visitor's own question, as isvara.io's Ask does today. A public answer that is confidently wrong works against isvara.io becoming the authority (GOAL-2), so questions open only on the author's word. Ask on isvara.io already receives spam, and an open endpoint costs money on every call, so an unlimited one is a bill and an abuse route.

Source: the author, 2026-11-28 ("look at Ask.io today at isvara.io. It is already answering live question. That's why I said it got spam"); R-PROTECT-001 to R-PROTECT-006 in isvara's [protection.md](https://github.com/e1-rahabok/isvara/blob/main/requirements/protection.md) (the limits chosen for Ask, reused here); RISK-10 (one vendor for hosting and the gateway).

Milestone: M3.5.

- Given a visitor of the public demo asks Agent E2 a question
- When the question is sent
- Then Agent E2 answers about the synthetic ACME data only, through the same API as PCM, with the demo's own caller secret (R-E2-032), and no page holds a key of the gateway or the lab
- And the platform's flood limit, a bot check and a per-address question limit apply before any model call, set no looser than isvara.io's Ask
- And a daily spending ceiling of its own, apart from isvara.io's, stops the model calls for the rest of the day when reached, and the visitor sees a plain notice and the stored explanations
- And one switch closes the questions at once, leaving the rest of the demo open
- And the switch starts closed, and opens only when the author says to open it (the graded answer set of DESIGN-19 is after release 1.0 and gates nothing); while closed, the panel shows the stored explanations and says that questions open soon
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

### R-PUBLIC-005 The L2 Monitor opens within 3 seconds on first load

Why: the L2 Platform engineer's Monitor showed "Loading…" for several seconds on first open, the slowest screen of the demo. A visitor who waits that long leaves. The wait is server work, not download: each answer is 10 to 71 KB. A cold open scored 27,878 virtual machines, and measured 7.8 seconds in a fresh process on the build machine before this change. It corrects the public demo, built in an earlier milestone, in the open one (DESIGN-21).

Source: DESIGN-32 (the public demo); the author, 2026-12-08 ("This part of PCM is the slowest. It says it is loading for a few seconds"; "Start those fixes as a spec-and-build change").

Milestone: M4.

- Given the L2 Monitor opened with no clock in the address, in a process that has served nothing yet
- When the page asks for the inventory tree and then the estate's Summary tab
- Then both answers are ready within 3 seconds in total, measured in the server, on the build machine
- And the clock the server uses when none is given is the start of the current 5-minute collection cycle, so every call of one visit shares one clock and one set of scores
- And the specification files are checked for a change at most once a second, not once for each virtual machine scored, and a request that arrives while the first parse runs waits for it
- And the synthetic data of one clock is made once, and the Executive page alone asks for it
- And no figure, name or status the page shows changes: a clock pinned in the address gives the same answers as before

Test scenarios:
- T-PUBLIC-005a (anywhere, automated by [test_first_load.py](../../pcm/l2/tests/test_first_load.py), run by [time_l2_first_load.py](../../tools/time_l2_first_load.py)): a fresh process answers the tree and the Summary with no clock in under 3 seconds in total. Without this change the same run takes 7.8 seconds, so the test fails.
- T-PUBLIC-005b (anywhere, the same test file): the unpinned clock has no seconds and a minute divisible by 5; a pinned clock is used as given.
- T-PUBLIC-005c (anywhere, the same test file): 1,000 calls for the specification, one second apart at most, look at no file.
- T-PUBLIC-005g (anywhere, the same test file): 16 threads asking for the specification at once in a fresh process all get it, three times in a row.
- T-PUBLIC-005d (anywhere, the same test file): the data of one clock is the same object when asked twice, and another object for another set of scenario stories.
- T-PUBLIC-005e (anywhere, the existing unit tests and page tests of every workspace, run in [tests.yml](../../.github/workflows/tests.yml)): they pass unchanged, which shows no figure moved.
- T-PUBLIC-005f (anywhere, by hand against the Vercel demo): the first open of the L2 Monitor shows its figures in under 3 seconds. Not run before this change: the demo's address answers a bot check to every automated client, so the time is read from the Vercel runtime logs or by the author's browser (see the pull request).
