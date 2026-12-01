# Contributing

Private Cloud Manager (PCM) is built from its specification. A contribution that changes behaviour starts with a change to the specification, not to the code.

## Ways to help

- **Report a defect.** Open an issue with the page or API address, what you expected, what you saw, and the commit. Do not include credentials or customer data. For a vulnerability, follow [SECURITY.md](SECURITY.md).
- **Review the specification.** The requirements in [`spec/requirements/`](spec/requirements) and each workspace's `spec/` folder say what PCM does. A requirement that is wrong, unclear or cannot be tested is worth an issue.
- **Improve a document.** Fix a sentence or a broken link in a pull request.
- **Change behaviour.** Open an issue first, so the change can be placed in the specification and its roadmap milestone.

## How the code is made

- AI generates all code in [`pcm/`](pcm) from the `spec/` folders and design notes beside it. The generated files of a workspace folder are not edited by hand: a hand edit is removed by the next regeneration.
- Change the specification first, then regenerate the code from it. A pull request that changes generated code without changing the specification is sent back.
- A pull request says how it was made. If an assistant wrote most of it, say so, and say what you checked by hand.

## Before a pull request

Run the tests listed in [pcm/README.md](pcm/README.md), section Test, from the repository root. Every one must pass:

```bash
python3 -m unittest pcm.executive.tests.test_executive -v
```

```bash
node pcm/executive/tests/executive.page.test.mjs
```

The same tests run in continuous integration on every pull request, with the workspace's checks across the repositories.

- One topic per pull request.
- Never weaken, skip or delete a test to make a change pass.
- No secrets, no lab addresses and no personal data in code, tests, documents or screenshots.
- Write in plain words, in short sentences. The workspace's [writing rules](https://github.com/e1-rahabok/private-cloud-workspace/blob/main/writing/README.md) apply.

## Where the plan is

The roadmap, open questions and specification that bind several repositories are in [private-cloud-workspace](https://github.com/e1-rahabok/private-cloud-workspace).
