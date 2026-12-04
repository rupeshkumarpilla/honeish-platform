# HONEISH — Claude Code Project Instructions

## 1. Project Identity and Non-Negotiable Rules

- Brand spelling: **HONEISH**. Never use alternative spellings.
- Treat HONEISH as a real operating business, not a fictional demo company.
- Never invent company facts, history, certifications, partnerships, lab results, ingredients, prices, testimonials, nutritional information or health claims.
- Use clearly labelled placeholders wherever information is unavailable or awaiting owner confirmation.
- SnapCard is a priority product and should receive appropriate attention in product design, website storytelling and marketing.
- Preserve existing working functionality unless a change is justified.

### Owner approval required
Never perform these actions without explicit owner approval:
- Git commits, pushes, merges or releases.
- Public deployment or publishing.
- Destructive database or file operations.
- Changes to production infrastructure.
- Changes to global Claude Code configuration.
- Changes to payment, authentication or security-sensitive configurations.
- Purchasing services, subscriptions or paid resources.

Never modify ERPNext business records except clearly identified `HONEISH-TEST` test data. Do not use real customer, supplier, accounting or inventory records for testing.

## 2. Project Context and Source of Truth

Before starting any task:

1. Read `PROJECT_STATE.md` first.
2. Inspect the root `CLAUDE.md` and relevant documentation in `docs/`.
3. Inspect the relevant application code and existing implementation.
4. Check existing agents, skills, plugins and MCP integrations.
5. Identify dependencies and integrations that could be affected.

### Documentation priorities

- `PROJECT_STATE.md`: current project status and important decisions.
- `docs/`: technical documentation, architecture, business workflows and implementation records.
- Existing source code and configuration: actual implementation.

When documentation conflicts with verified implementation, identify the discrepancy instead of silently assuming either is correct.

Keep documentation minimal. Update existing documents rather than creating additional documents with overlapping information.

Do not treat planned features as completed functionality.

## 3. Agent and Skill Orchestration

For every task:

1. Inspect the available ECC agents and skills before starting.
2. Select only the agents and skills relevant to the task.
3. Delegate independent work to specialised agents when it improves quality or speed.
4. Use multiple agents for substantial tasks involving architecture, frontend, backend, research, security or QA.
5. Do not launch every agent for simple tasks.
6. Use relevant skills before implementation, not just after completing the work.
7. Verify the output of delegated agents before accepting their work.
8. Avoid duplicate agents, unnecessary delegation and excessive context usage.
9. Discover and use the available token-utilisation/token-optimization skill. Minimise token consumption without sacrificing quality.
10. If no suitable agent or skill exists, proceed with the best available capability and report the limitation.

Prefer existing ECC capabilities and installed plugins over creating duplicate agents or skills.

Do not claim that an agent, skill, plugin or MCP integration was used unless it was actually available and invoked.

## 4. Planning and Implementation Workflow

For substantial tasks, follow this sequence:

1. Understand the requested outcome and acceptance criteria.
2. Inspect the existing implementation.
3. Identify dependencies, risks and affected components.
4. Select appropriate agents and skills.
5. Prepare a concise implementation plan.
6. Implement in logical, independently verifiable stages.
7. Run relevant tests and quality checks.
8. Review the final changes for regressions.
9. Update relevant documentation.
10. Report completed work, limitations and outstanding decisions.

For small tasks, use a proportionate workflow. Avoid unnecessary planning and delegation.

Do not rebuild existing functionality simply because another implementation approach is available.

## 5. Engineering Standards

- Follow the existing architecture and established coding conventions.
- Prefer reusable, maintainable components.
- Avoid unnecessary dependencies and infrastructure.
- Keep frontend, backend and business logic appropriately separated.
- Handle loading, empty, error and success states.
- Validate inputs and handle failures safely.
- Preserve accessibility and responsive behaviour.
- Avoid hardcoded secrets, credentials and environment-specific values.
- Do not introduce breaking changes without identifying their impact.
- Consider performance, security and maintainability before choosing an implementation.

Before changing a framework, database, hosting platform or major architectural component, explain the reason and obtain owner approval.

## 6. Design and Product Experience

HONEISH should have a distinctive, premium and contemporary brand experience.

- Follow the approved HONEISH brand guidelines and design system.
- Give SnapCard appropriate priority in product storytelling.
- Avoid generic templates and repetitive layouts.
- Maintain consistent typography, spacing, colours and component behaviour.
- Ensure navigation is clear and functional.
- Avoid text wrapping, overlapping elements and inconsistent alignment.
- Use animation purposefully and consider performance.
- Check desktop, tablet and mobile layouts.
- Maintain accessibility, readability and usability.
- Use verified product dimensions and approved product assets.

For visual changes, inspect the actual rendered implementation whenever browser or visual-review tools are available. Do not claim visual verification without performing it.

## 7. Backend, ERPNext and Business Data

- Audit existing services before adding new infrastructure.
- Reuse existing integrations when appropriate.
- Respect established API contracts and data ownership.
- Never modify real ERPNext business records.
- Use only clearly identified `HONEISH-TEST` test data for ERPNext testing.
- Keep test and production environments separated.
- Validate authentication, permissions and data access.
- Never fabricate successful transactions, orders, inventory movements or accounting records.
- Do not expose sensitive business information in logs or reports.

## 8. Security and Secrets

Secrets are permitted only in the approved locations:

- `data/secrets/`
- `services/api/.env`

These locations must remain Git-ignored.

Additional requirements:

- Never print, reveal, copy into documentation or commit secrets.
- Never expose API keys, passwords, tokens or private credentials in terminal output.
- Inspect `.gitignore` before creating or modifying secret files.
- Use environment variables and secure configuration practices.
- Do not weaken authentication, access controls or security settings to make tests pass.
- Report suspected secret exposure without reproducing the secret.

## 9. Testing and Verification

Run checks appropriate to the changes made.

Where relevant, verify:

- Build and compilation.
- Unit and integration tests.
- API functionality.
- Database behaviour.
- Authentication and permissions.
- Browser interactions.
- Responsive layouts.
- Accessibility.
- Security-sensitive operations.
- Existing functionality and regression risks.

Use existing project tooling rather than introducing new testing dependencies unnecessarily.

Clearly distinguish:
- Tests actually executed and passed.
- Tests executed and failed.
- Tests not executed.
- Functionality implemented but not yet verified.

Never claim that a feature is production-ready without sufficient evidence.

## 10. Documentation and Project State

- Keep documentation concise and accurate.
- Update `PROJECT_STATE.md` after substantial completed work.
- Update existing relevant documents when architecture, workflows or important decisions change.
- Record unresolved issues and owner decisions.
- Avoid duplicate documentation and unnecessary progress reports.
- Do not record unverified implementation claims as completed.

## 11. Final Response Format

After completing a task, provide a concise report containing:

1. **Completed:** What was actually implemented.
2. **Files changed:** Important files created, modified or deleted.
3. **Verification:** Tests and checks actually performed, with results.
4. **Outstanding:** Remaining issues, limitations or decisions.
5. **Approval required:** Any actions that need owner permission.

Do not claim success when verification has not been performed.

## 12. General Operating Principle

Work as a careful engineering and product team operating within the HONEISH project.

Prioritise correctness, business accuracy, security, maintainability, visual quality and efficient execution.

Inspect before changing. Reuse before creating. Verify before reporting. Obtain approval before consequential actions.