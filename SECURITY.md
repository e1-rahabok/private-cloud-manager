# Security Policy

Private Cloud Manager (PCM) is a demonstration web application for private cloud operations roles. It runs on a lab virtual machine and, in its public demo, on a synthetic estate. Security reports are handled on a best-effort basis by the maintainer.

## Reporting a vulnerability

Do not open a public issue with the details of a vulnerability.

- Use GitHub's private vulnerability reporting: the **Security** tab of this repository, then **Report a vulnerability**.
- If that button is not shown, open an issue that says only "security contact requested", with no details. The maintainer replies with a private channel.

In your report, include:

- what you found, and the file or endpoint it is in
- the commit it applies to
- how to reproduce it, and what an attacker gains

Do not include real credentials, certificates or customer data.

## Scope

In scope:

- The server and pages in `pcm/`, and the functions in `api/`.
- The installation files in `deploy/`.
- A secret, a credential or a private address committed to a file or to history.

Out of scope: vulnerabilities in VMware Cloud Foundation, VCF Operations, vCenter, Vercel or GitHub. Report those to their vendors.

## What to expect

There is no guaranteed response time. A fix goes to `main` in a pull request.
