# Resume Screening Bot — Requirements & Handoff Brief

Dec 2, 2026 · @Shivam

## 1. Handoff summary

Zemonk is building an internal bot that screens campus resumes for HR. It reads an Excel sheet of candidates, checks each resume link, applies rules plus an LLM judgment, and returns the same Excel with added Status, Score and Reason columns. Requirements were agreed in a design discussion in December 2026; no code exists yet.

How to use this page if you are an AI or developer picking the project up:

- Sections 2 to 4 are decisions made by the product owner (Shivam). Do not reopen them without asking.
- Section 10 lists what is still undecided. Ask before assuming an answer.
- Section 11 and the engineering doc give the build order. Start with the rules engine, not the LLM.
- The owner is a Python and full-stack developer who is new to building LLM apps, so explain AI-specific choices briefly and show working code early.

Engineering rules (stack, architecture, patterns, folder structure, naming, quality gates and backend milestones) are in the companion document **Engineering Standards & Architecture**. Read it before writing code.

## 2. Problem and users

HR receives 10 to 250+ resumes per campus drive as links in an Excel sheet and opens each one by hand to shortlist. The bot replaces that first manual pass.

- **User:** HR or recruiter at Zemonk, screening candidates for one job opening at a time.
- **Input:** an Excel file from campus with candidate details and one resume link per row. Links are expected to be public (Google Drive or other sites).
- **Hiring flow after the bot:** shortlist, then a telephonic round, then one or two more rounds.
- **Scope now:** internal tool for Zemonk.
- **Scope later:** possibly sold to other companies, so rules and skills must be configurable per job, not hard-coded for Zemonk.

**Why it helps:** it saves hours of opening links, applies the same rules to every candidate, and gives a written reason for every rejection that HR can defend.

## 3. Decisions locked in

These were settled in discussion. Treat them as requirements.

| Area | Decision |
| --- | --- |
| Target user | Recruiter tool: HR screening many resumes for one job. Not a job-seeker resume checker (possible later as a free add-on). |
| What "ATS score" means | A job-to-resume match score built by us. No universal ATS score exists; every ATS scores differently. |
| Approach | Rules first (free, exact). LLM only for resumes that pass the rules. |
| Input and output | Excel in. The same Excel back with added columns: Status, Score, Missing skills, Reason. |
| CV length | Up to 2 pages passes. 1 page is the norm and is a small bonus. More than 2 pages is rejected. |
| Resume link | Must be public. A private or inaccessible link is rejected, with its own visible status so HR can review that list. |
| Project and GitHub links | Every project listed must have a working link. If no projects are listed, a GitHub link at the top is mandatory. |
| Tie-breakers | Formatting, font consistency and spelling errors count only when HR must cut down to a few candidates. |
| Skills | Stack-agnostic competencies. A tech-stack mismatch does not cause rejection: a Spring Boot candidate for a Node.js role passes. |
| Link verification | Use the free GitHub API to confirm the profile exists and has public repos. |
| Models | Provider-agnostic. Free tier or local model for development, a cheap paid model for real candidate data. Budget undecided. |
| Chat | Wanted: ask the bot about candidates. Built after the core pipeline. |
| Final decision | A human decides. The bot ranks and explains. |

## 4. Screening rules

Rules run in the order below. A candidate who fails a hard rule is rejected with a stored reason and the rule's evidence, and the LLM is never called for that candidate. Every result has one of three statuses: Recommended, Rejected or Needs review. Auto-reject only what is certain and in the candidate's control. Anything uncertain or caused by our tooling (timeout, rate limit, unreadable file, unsupported link host) becomes Needs review.

**Hard rules (reject if failed)**

| Order | Check | Outcome if it fails |
| --- | --- | --- |
| 1 | Resume link opens publicly (Google Drive files and Google Docs). Retry twice. | Rejected: link not public, for a clear no-access. Needs review: link problem, for a timeout, server error, rate limit or unsupported host. |
| 2 | Resume text can be read. | Needs review: file unreadable, for example a scanned image. |
| 3 | Resume is 2 pages or fewer. | Rejected: more than 2 pages |
| 4 | A phone number or email is found in the Excel row or the CV. Otherwise contact details are only a soft point. | Rejected: no contact details |
| 5 | All must-have competencies appear in the resume (see below). | Rejected: missing must-have skill, with the skill named |
| 6 | Every project listed has a working link. Long timeout and one retry for slow free-tier sites. | Rejected: project link missing or broken. Needs review if the site only timed out. |
| 7 | If no projects are listed: a GitHub link is at the top, opens, and the account has public repos (GitHub API). | Rejected: no valid GitHub link |

**Soft rules (affect score only)**

- Formatting consistency, font sizes, spelling errors. These matter mainly as tie-breakers when HR needs only a few candidates.
- 1-page resume (small bonus).
- Nice-to-have skills from the company stack.
- Project quality and GitHub activity, judged by the LLM.

**Skills: competencies, not tech names**

Each job has two editable lists. This is the starting set suggested for a software development role, to be adjusted by HR.

| List | Suggested starting content | Effect |
| --- | --- | --- |
| Must-have (stack-agnostic) | One backend language, any backend framework, SQL or database basics, REST APIs, Git, OOP and DSA basics | Missing means reject |
| Nice-to-have (company stack) | Node.js, Express, MongoDB | Present means bonus points only |

The bot keeps an **equivalence map** so that "backend framework" matches Node.js with Express, Spring Boot, Django, Flask, .NET and similar. In v1, HR picks competencies from a list. In a later version HR can paste a job description and the AI proposes the must-have and nice-to-have split for HR to edit.

**Where a skill must appear:** the skills section is checked first. If a must-have skill is missing there but clearly appears in a project or experience entry, the candidate passes with a note (recommended; owner to confirm). A skill found nowhere in the resume is a rejection.

## 5. End-to-end flow

&#91;embedded content: resume screening flow · 2 decisions, 1 rejection path\]

A resume stops at the first failed check and keeps its reason. Only resumes that pass the hard rules reach the LLM, and HR decides who moves on to the phone round.

## 6. Features by phase

v1 and v1.5 are agreed. v2 and later are proposals that the owner has not confirmed yet.

| Phase | Features |
| --- | --- |
| v1: screening pipeline | Excel upload. Resume fetch from links. PDF and DOCX parsing. Hard rules from section 4. GitHub API check. LLM score and reason for resumes that pass the rules. Ranked results. The same Excel returned with Status, Score, Missing skills and Reason columns. Per-job editable skill lists, saved as job templates. Column mapping with saved templates. Three statuses with HR override and an audit log. Resumable batch runs with progress. Duplicate detection. Quote-backed reasons and PII stripping before the LLM. Retention and delete. An HR-labelled test set. |
| v1.5: chat | Ask the bot about stored results. Examples: "show candidates with a GitHub link and score above 70", "why was this candidate rejected", "who knows Spring Boot but not Node.js", "compare these two candidates". |
| v2: pipeline tracking (proposed) | Stages: Shortlisted, Phone round, Round 2, Round 3, Selected or Rejected, with notes per round. Duplicate candidate detection. Interview questions generated from each candidate's gaps. Email templates for shortlisted and rejected candidates. Paste a job description and get a suggested skills split. Per-campus analytics (pass rate, top rejection reasons). Re-run with changed rules without refetching. |
| Later (proposed) | Multiple companies, each with separate data. Resume import from Gmail or job portals. Red-flag checks such as date gaps and inconsistencies. |

**Chat design rule:** the chat answers from the structured results saved in the database, not by re-reading raw resumes. That keeps answers fast, cheap and free of invented details, so v1 must store every extracted field and every rule result.

## 7. Architecture and data model

&#91;embedded content: system architecture · 7 components, 3 outside services\]

The API accepts the upload and returns at once. The worker processes resumes one by one from the queue, because fetching links and calling an LLM is slow. Every result is saved, which is what makes the later chat possible.

**Stack and engineering standards:** the stack, architecture, patterns, folder structure and naming are defined in the Engineering Standards & Architecture document, which takes precedence on engineering questions. The data model below is a suggested starting point.

**Suggested data model**

| Table | Key fields |
| --- | --- |
| jobs | id, title, must-have competencies, nice-to-have competencies, created at |
| candidates | id, job id, name, phone, email, resume URL, Excel row number |
| resume\_extracts | candidate id, page count, extracted text, skills found, project links, GitHub URL, fetched at |
| screening\_results | candidate id, status, failed rule, score, reason, missing skills, model name, prompt version |
| overrides | candidate id, HR user, old status, new status, note, time |

Add a company id column to every table from day one. It costs nothing now and avoids a painful migration if the tool is sold to other companies.

## 8. Model strategy

Most screening criteria need no LLM. Page count, skill matching and link checks are plain code. The LLM is used only for judgment: whether the CV is well made, whether skills are shown in real work, the 0 to 100 score, and the written reason. It runs only on resumes that pass the hard rules, which cuts the number of paid calls.

| Option | Quality | Cost | Privacy | Setup effort |
| --- | --- | --- | --- | --- |
| Paid API (Claude, Gemini, OpenAI) | Best | Pay per use. Small models are cheap; confirm current pricing before budgeting. | Paid plans usually do not train on submitted data; confirm in each provider's terms. | Lowest |
| Free-tier API | Same models, but rate limited | Free | Free tiers may use submitted data to improve models, so do not send real candidate data. | Lowest |
| Open-source, self-hosted (Llama, Qwen, Gemma via Ollama) | Weaker on messy resumes | Software is free; a GPU server is not | Best, since nothing leaves your server | Highest |

**Recommendation**

- Develop on a free tier or a local model, using fake or sample resumes only.
- Run real candidates on a cheap paid model.
- Write the LLM call behind one thin interface (or a library such as LiteLLM) so switching provider is a config change.
- Choose self-hosted open-source only if the company forbids resumes leaving its own servers.

**How to call the LLM:** send the extracted resume text plus the job's skill lists, ask for strict JSON (score, reasons, missing skills), keep temperature low, and store the prompt version with each result so scores can be explained later.

## 9. Risks and guardrails

The principle: auto-reject only what is certain and in the candidate's control; everything uncertain goes to Needs review. The biggest practical risk is resume links, not AI.

| Risk | Control |
| --- | --- |
| Wrong auto-rejections | Three statuses. Auto-reject only certain failures. Every rejection shows its rule and evidence. HR can override any status and each override is logged. A test set of 30 to 50 HR-labelled resumes is re-run after every rule or prompt change. |
| Link failures | Drive files are fetched through the official Drive API, not by scraping share pages. Retry with backoff. Timeouts, server errors and rate limits become Needs review. Only a clear "no access" is rejected. Slow free-tier project sites get a long timeout and one retry first. |
| Unreadable files | Scanned or unreadable resumes become Needs review, never Rejected. |
| Malicious URLs and files | Domain allowlist (Drive, Docs, GitHub), private IP addresses blocked, limits on file size, pages and time, content-type check. |
| Prompt injection | Resume text is data only. Output must be schema-valid JSON. Hard rules decide rejections and the LLM can only rank. Tests include resumes with hostile or hidden instructions. |
| LLM hallucination | Low temperature. Each reason carries a quote from the CV, and code verifies the quote exists. |
| Privacy | Name, contact details, photo and college are stripped before the LLM sees a resume. HTTPS, encryption at rest, a retention period with auto-delete, and a delete button. Only fake data on the free Gemini tier. Confirm DPDP Act obligations with the company. |
| Bias | Scoring uses skills and evidence only. Outcomes are reviewed per campus. A human makes the final decision. |
| Batch reliability | One bad file never stops a batch. Idempotent stages, resumable runs, cached extracts, retry with backoff for Gemini and GitHub. |
| Excel handling | Column mapping with confirmation and saved templates. Original columns are never modified. Cells starting with =, +, - or @ are escaped on export to prevent formula injection. |
| Access control | No login in v1, but all access goes through one tenant and user context and every table has `tenant_id`. Before real resumes sit on a shared server, add at least a simple login or a VPN. |
| Vendor lock-in | LLM, storage and fetchers sit behind interfaces. |

## 10. Answered questions and open items

Answers from the owner are recorded first. Ask before assuming an answer to anything still open.

**Answered**

| Question | Answer |
| --- | --- |
| Product name | Keep "Resume Screening Bot" as a placeholder and rename later. |
| Unreadable resume | Flag as Needs review. Do not reject. |
| Shortlist cut | Rank, do not threshold. HR picks the top N. A score floor only marks "Not recommended" and never rejects. |
| Contact details | A soft point. Reject only if there is no phone number and no email in the Excel row or the CV. |
| Link hosts | Normally public Google Drive links. v1 supports Drive files and Google Docs. Other hosts become Needs review: unsupported link. |
| Excel columns differ per campus | Auto-detect, confirm, remember: header synonym matching, HR confirms a preview, and the mapping is saved per layout. |
| Skills input | v1: pick from a built-in competency list plus custom skills, saved as job templates. Job-description paste comes later. |
| LLM | Free Gemini API during development with fake data only. Provider and budget are decided after development. |
| Login and tenants | No login for now. Tenant and user come from one context seam, and every table has `tenant_id`. Tenants are managed if the tool is sold. |

**Still open**

- [ ] Does an email address count as valid contact, or is a phone number required?
- [ ] A must-have skill missing from the skills section but clearly present in a project: pass with a note (recommended) or reject?
- [ ] Is a photo on the CV ignored or a soft point? (Photos are stripped before the LLM either way.)
- [ ] Hosting: company server or cloud, decided after development.
- [ ] LLM provider and monthly budget for production.

## 11. Next steps in build order

The backend is built first, in milestones M0 to M8 with a definition of done for each. They are listed in section 7 of the Engineering Standards & Architecture document. Milestones M0 to M5 already give HR a useful tool with no LLM cost, so put it in HR's hands before starting M6 (LLM scoring).

After the backend is signed off:

1. Build the frontend: upload with mapping preview, results grid with filters, HR override, job templates.
2. Add chat over the stored results (v1.5).
3. Add pipeline tracking and the other v2 items, only after HR uses v1.
