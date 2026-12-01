# Requirements: PCM's security

What PCM's server checks before it accepts a write, and what its audit record says about who acted. PCM has no sign-in: it is a demo on a private network (the author, 2026-12-01: "No need login to PCM as it's just a demo."; ASSUMPTION-9 and DESIGN-24 in the workspace's [brief](https://github.com/e1-rahabok/private-cloud-workspace/blob/main/spec/brief.md) and [system design](https://github.com/e1-rahabok/private-cloud-workspace/blob/main/spec/design/system.md)).

### R-PCMSEC-001 A write is accepted only from PCM's own page

Why: the operator's browser sits on the private network, so a web page on another site that the operator opens could post a change of cases and decisions to PCM; the private network alone does not stop the operator's own browser.

Source: the security review of 2026-12-01 ([security-review.md](https://github.com/e1-rahabok/private-cloud-workspace/blob/main/spec/design/security-review.md), finding SEC-9); R-WS-037; DESIGN-24; ASVS V4.2.2 and V13.2; the author, 2026-12-01 (no sign-in for PCM, the fix needs none).

Milestone: M4.

- Given a request that changes data in PCM (a POST)
- When PCM receives it
- Then it is refused with HTTP 403 unless its `Content-Type` is `application/json`, its `Origin` header is absent or names a host of PCM's configured list, and its `Host` header is on that list
- And a refused request changes nothing and writes no audit record

Test scenarios:
- T-PCMSEC-001a (anywhere, automated by a test of the PCM server in `pcm/`, to write): a POST sent as `text/plain` with a JSON body, a POST with `Origin: https://example.org`, and a POST with a `Host` outside the list are each refused with 403 and leave the case store unchanged; the same POST as `application/json` from the PCM origin succeeds. A server that checked nothing would accept the first three, so this fails when the reason on the Why line is not met.

### R-PCMSEC-002 The audit record says that the name of the actor is a claim

Why: with no sign-in, the name in the record comes from the request, so a reader of the record must not take it for a verified person; the client address beside it is the most the server can say without identity.

Source: the security review of 2026-12-01 ([security-review.md](https://github.com/e1-rahabok/private-cloud-workspace/blob/main/spec/design/security-review.md), finding SEC-10); R-WS-037; DESIGN-24; ISO 27002 8.15; the author, 2026-12-01 (no sign-in for PCM; the outcome is in the review's section Decision of the author).

Milestone: M4.

- Given a change that PCM writes to its append-only record
- When the record is written
- Then it keeps the name the request gave, labelled as a claimed name wherever PCM shows it, and the address the request came from, in a field beside it
- And the page and the documentation of PCM say that no sign-in exists and that the name is a claim
- And the column `client_address` is listed in the schema file [database-schema.sql](../../pcm/core/spec/database-schema.sql), which the store is generated from, as optional text
- And the new address field is optional and additive: no contract C1 to C5 of the workspace's system design names the audit record, and a reader of an older record that lacks the field still works
- And a customer who needs a verified identity needs a sign-in, which release 1.0 does not build (ASSUMPTION-9)

Test scenarios:
- T-PCMSEC-002a (anywhere, automated by a test of the PCM server in `pcm/`, to write): a POST with the claimed name `alice` from a test client address writes a record whose claimed name is `alice` and whose client address is that address; the record view labels the name as claimed.
- T-PCMSEC-002b (anywhere, page test, to write): the page that shows the record and the README each carry the sentence that the name is a claim and that PCM has no sign-in.

### R-PCMSEC-003 PCM's server limits what it reads and sends security headers

Why: a request with a huge, negative or malformed `Content-Length`, or one that never finishes, holds a worker or drops the connection, and a page with no framing or content policy can be framed or sniffed; on the lab VM no platform in front applies these limits.

Source: the security review of 2026-12-01 ([security-review.md](https://github.com/e1-rahabok/private-cloud-workspace/blob/main/spec/design/security-review.md), finding SEC-11); R-WS-037; DESIGN-24; ASVS V13.1 and V14.4; ISO 27002 8.9; R-PCMSEC-001.

Milestone: M4.

- Given a POST to PCM's server that passed the checks of R-PCMSEC-001 (a refusal there is answered first, 403, before any length is read)
- When its `Content-Length` is not made only of the ASCII digits 0 to 9 (`-5`, `1_0`, `+5` and `abc` are refused)
- Then the server answers 400 from the header alone, reads no body and keeps running
- And a `Content-Length` above 1 MB (1048576 bytes) gets 413 the same way
- And a connection that sends nothing for the read timeout is closed, 30 seconds by default, set lower for tests by the environment variable `PCM_READ_TIMEOUT_SECONDS`
- And every response carries `X-Content-Type-Options: nosniff` and this `Content-Security-Policy`: `default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'`, which PCM's pages need because they hold inline scripts and styles

Test scenarios:
- T-PCMSEC-003a (anywhere, automated by a test of the PCM server in `pcm/`, to write): POSTs with `Content-Length` of `99999999`, `-5`, `1_0` and `abc` end as stated, and the server answers the next request; with `PCM_READ_TIMEOUT_SECONDS=1`, a connection that sends nothing is closed within 3 seconds. A server with no limits would read, hang or crash, so this fails when the reason on the Why line is not met.
- T-PCMSEC-003b (anywhere, the same test): a POST with `Origin: https://example.org` and `Content-Length: -5` gets 403, not 400.
- T-PCMSEC-003c (anywhere, the same test): a page response and an API response each carry both headers.
- T-PCMSEC-003d (anywhere, page test in a real browser, to write): each PCM page loads under the policy with no console error from it, and its scripts run.
