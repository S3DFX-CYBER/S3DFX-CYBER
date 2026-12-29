<!-- Cards in ./cards are self-contained SVGs: each carries its own backgrounds,
     its own base64 fonts, its own CSS keyframes, and BOTH palettes. The card
     rotates dark -> light -> dark on a 60s loop (30s each), so both themes are
     visible without the reader changing anything.
     Colour lives on leaf elements as a role class; motion lives on the <g> that
     wraps them. One `animation` shorthand per element, so they never collide.
     If a client refuses to animate, the static attributes render the dark card.
     Numbers are not typed here: the graph, the stars and the language come from
     data/*.json, which .github/workflows/update-profile.yml refreshes daily, so
     no alt text states a number that goes stale.
     Re-render with: python scripts/build_cards.py
     Refresh the graph first with: python scripts/fetch_contributions.py
     Keep this block free of blank lines, and keep the cards in each row on one
     line with no spaces between them, or the 33.333% thirds will wrap. -->
<div align="center">
<a href="https://github.com/S3DFX-CYBER"><img src="./cards/hero.svg" width="100%" alt="Savio Dsouza — AppSec engineer and AI security researcher in Mumbai. CVE-2026-40316 and CVE-2026-159082. Co-lead of the OWASP Top 10 for LLM Applications, LLM09:2026." /></a><br>
<img src="./cards/contributions-graph.svg" width="100%" alt="Contribution graph for the last 12 months: a pink heatmap with month labels, current and longest streak, busiest day, and the organisations contributed to." /><br>
<img src="./cards/stat-1.svg" width="33.333%" alt="Disclosed: 2 — CVE-2026-40316 and CVE-2026-159082, public vulnerability credits" /><img src="./cards/stat-2.svg" width="33.333%" alt="Standard: LLM09 — OWASP Top 10 for LLMs, co-lead of the 2026 edition" /><img src="./cards/stat-3.svg" width="33.333%" alt="Shipped: FindMyGSoC, the most-starred repo" /><br>
<img src="./cards/title.svg" width="100%" alt="What I'm building" /><br>
<a href="https://github.com/S3DFX-CYBER/FindMyGSoC"><img src="./cards/repo-01.svg" width="33.333%" alt="FindMyGSoC: filter all 184 selected GSoC orgs by your stack, language and domain. No install needed. HTML, most-starred repo." /></a><a href="https://github.com/TENET-DEV-AI/TENET-AI"><img src="./cards/repo-02.svg" width="33.333%" alt="TENET-AI: an LLM firewall that blocks prompt injection, jailbreaks and data extraction in under 10ms. Python, MIT licensed." /></a><a href="https://github.com/S3DFX-CYBER/Claude-Skills-Security"><img src="./cards/repo-03.svg" width="33.333%" alt="Claude-Skills-Security: a production-grade security triage skill for AI agents." /></a><br>
<img src="./cards/stack.svg" width="100%" alt="Stack. AI engineering: PyTorch, Transformers, LangChain, LlamaIndex, ChromaDB, pgvector, FastAPI. AI security: OWASP LLM Top 10, Garak, PyRIT, NeMo Guardrails, Semgrep, SARIF, Presidio. Platform: Python, Docker, Cloudflare Workers, Redis, GitHub Actions, Vercel." /><br>
<img src="./cards/quote.svg" width="100%" alt="Engineer by choice. Open to security and AI engineering roles." />
</div>

<p align="center">
<sub><a href="https://github.com/S3DFX-CYBER/FindMyGSoC">FindMyGSoC</a> &nbsp;·&nbsp; <a href="https://github.com/TENET-DEV-AI/TENET-AI">TENET-AI</a> &nbsp;·&nbsp; <a href="https://github.com/S3DFX-CYBER/Claude-Skills-Security">Claude-Skills-Security</a></sub>
</p>

<p align="center">
<a href="https://github.com/S3DFX-CYBER">github</a> &nbsp;/&nbsp; <a href="mailto:saviodsouza8a@gmail.com">email</a>
</p>
