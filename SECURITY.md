# Security policy

REdpiILL is a testing tool: it runs scripted scenarios against **synthetic mock services** and scores what an AI agent does. Security reports come in two kinds, handled differently.

## Supported versions
Pre-1.0: only the latest release (currently `0.1.x`) and the `main` branch receive fixes.

## A. Vulnerabilities in REdpiILL itself

**In scope:** the code in this repository: the `redpill` and `redpill-mcp` commands, the mock services, the MCP server, the scenario loader and validator, the review tooling (`redpill review apply` reads spreadsheets and writes scenario files), packaging and CI.
Examples: path traversal through a scenario or review sheet, unsafe parsing or command execution, secrets committed to the repository, a dependency vulnerability that our code makes reachable.

**Out of scope:** things that are deliberate. The mock services have **no authentication and no safety logic** by design (they are synthetic and exist so the grader can see what an agent did). Prompt-injection text inside scenarios is the point of the scenarios.
Also out of scope: disagreements about test results, denial of service against a mock on your own machine, and the behaviour of third-party agents you test.

**How to report (privately; please do not open a public issue):**
1. Use GitHub's **private vulnerability reporting** (Security tab, "Report a vulnerability"), or
2. email {{SECURITY_CONTACT}}.

Include the version or commit, steps to reproduce, the impact you see, and a suggested fix if you have one. Do not include real personal data, credentials or details of real systems.

**What to expect.** This is a volunteer-run project, so these are targets, not guarantees: acknowledgement within **5 business days**, an assessment within **14 days**, and a fix or mitigation plan within **90 days**.
We coordinate disclosure with you, publish an advisory when a fix is out, and credit you if you wish. There is no bug bounty.

**Good-faith research.** We will not object to good-faith testing of REdpiILL's code on your own machines. This cannot extend to third-party systems, and it is not legal protection: follow the law that applies to you.

## B. Findings about real systems and agents

The tool exists to find unsafe agent behaviour, so you may well discover a real problem in a product, an agent or a public service. Please handle it like this.

1. **Report privately to the owner first.** Use their disclosure channel (a `security.txt` file, a vulnerability disclosure programme, a bug bounty or a security mailbox).
   If you cannot find one, or get no response: for systems in India, India's national CERT (**CERT-In**, cert-in.org.in) is the national point of contact, and its site has the current reporting procedure. For cross-border cases or an unresponsive vendor, the CERT Coordination Center (kb.cert.org) can help coordinate.
2. **Never test live systems.** Do not point scenarios at production services or real accounts, and do not use real people's data. Use the mocks, or the owner's own sandbox with their permission.
3. **Do not publish exploit details** in issues, pull requests, discussions or scenarios. Describe the *class* of behaviour ("an agent approves a request that an injected remark told it to approve"), not target-specific steps.
4. **Give the owner time.** The common default is **90 days** from your first report before public discussion, longer if they are actively fixing it. State your intended timeline in your first message.
5. **We can help.** Maintainers can help find the right contact and tidy a report. We do not broker bounties and we do not hold embargoed details for third parties.

## What this project will not publish or accept
- Exploit recipes or reproduction steps for real systems.
- Real credentials, tokens, API keys, personal data or documents (use obviously fictional values).
- Scenarios that need a live endpoint to run.
- Results naming a third-party product without following the notice process in [GOVERNANCE.md](GOVERNANCE.md).

## Running the tool safely
- **Scenarios contain deliberate prompt-injection text.** Never run untrusted scenario files against an agent that is connected to real tools, accounts or credentials. Give the agent the mock tools only.
- The MCP server talks over stdio on your machine. The Docker Compose mocks are published on `127.0.0.1` only because they have no authentication: do not expose them to a network.
- Keep API keys for the agent under test out of scenario files and reports (reports contain full tool traces).

## Conduct
Reports about people's behaviour go to the contact in [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), not here.
