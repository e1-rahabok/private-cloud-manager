# Third-party notices

What this repository holds or ships that is not the author's, with its owner, its licence and where it is used (R-WS-032 in the workspace's [workspace.md](https://github.com/e1-rahabok/private-cloud-workspace/blob/main/spec/requirements/workspace.md)). The repository has no licence file of its own, by the author's decision (Q-WS-147, 2026-12-01).

## Code that ships

[`requirements.txt`](requirements.txt) pins the one Python dependency, and CI audits it with `pip-audit`. PCM's own pages are plain JavaScript with no package and no CDN. Two pages of the author's papers are the exception, below.

| Package | Owner | Licence | Used for |
| --- | --- | --- | --- |
| `pyyaml` | the PyYAML authors | MIT | reading the workspaces' documents (`pcm/docs_workspace`) and in the tests |

The page tests install Playwright (Apache-2.0, Microsoft) in CI only; it ships nowhere.

## Fonts

- Manrope (The Manrope Project Authors), weights 400 to 800, SIL Open Font License 1.1, with its licence file in [`pcm/core/pages/fonts/`](pcm/core/pages/fonts).

## Loaded from a CDN

- Chart.js 4 (MIT, the Chart.js contributors), loaded from `cdn.jsdelivr.net` by the two pages [`author-papers/Cluster Capacity.html`](author-papers/Cluster%20Capacity.html) and [`author-papers/Cluster Performance.html`](author-papers/Cluster%20Performance.html). The pages are the author's papers, not part of PCM, and show no chart when the CDN is unreachable.

## Screenshots and papers

- The screenshots under `demo/screens/` and `pcm/*/screenshots/` show PCM's own pages.
- The images under `author-papers/` belong to the author's papers. Not checked: who took each image, and whether any shows a Broadcom product screen; the author confirms this before the list is final.
- The papers are the author's own work (CONSTRAINT-11).
