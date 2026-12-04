# SkillForge AI — pitch one-pager

**TECHSEIGE · 24 hours · React + FastAPI · no paid APIs**

---

## One line

SkillForge AI is an explainable career agent: you give it your skills, certifications and constraints, and it returns a weighted skill-gap analysis, a dated week-by-week roadmap and a narrated AI video brief — with every number traceable to a formula you can inspect.

## The problem we picked

The brief asked for an agent that takes skills and certifications and produces AI videos, a skill-gap analysis and an overall roadmap. Most hackathon answers stop at a chat box that lists courses. That fails the three things the judges actually score: **personalisation**, **practical value**, and **responsible, explainable guidance**.

## What we built

A four-surface product:

1. **Intake** — target role, skills with honest levels, certifications, weekly hours, timeline. Autocomplete over 68 skills and 10 role rubrics.
2. **Live agent run** — a streamed trace: plan → parse → retrieve rubric → score gaps → prioritise → schedule → generate video → critique → reflect. Every step names its tool and duration.
3. **Dashboard** — readiness ring, coverage radar, ranked gap cards with reasons and free resources, a dated phase-by-phase roadmap, a first-week checklist, a proof plan and interview drills.
4. **AI video brief + explainability + grounded chat** — a seven-scene narrated storyboard generated from the plan, a published formula and weights table, and a chat that answers only from the user's own analysis.

## Why it is personal

The plan is a pure function of the input. Change the weekly hours and the phase boundaries, dates, feasibility verdict and video narration all change. Change a skill level and the readiness score, gap ordering and top-three video scenes change. We demo this live with the what-if sliders.

## Why it is practical

No "learn data science" anywhere. Outputs are:

- dated weeks (`2026-12-04 → 2026-12-24`), not vague phases
- named free resources with hour estimates (`SQLBolt · 12h · free`)
- one portfolio artefact per phase, with the hiring signal it proves
- a first-week checklist you can start on Monday
- interview drills: technical, portfolio, behavioural

## Why it is responsible and explainable

- **Published formula:** `readiness = 100 × Σ(weight × min(1, current ÷ required)) ÷ Σ(weight)`. Attainment is capped, so one strong skill cannot mask a missing core skill.
- **Published ranking:** `priority = gap × weight × (0.6 + 0.08 × demand)`.
- **Weights table** on screen for every requirement, with current level, bar and attainment.
- **Evidence labels:** self-reported, certification, project, work — each with a different reliability.
- **Confidence** is driven by evidence quality, not by the score.
- **The critic can disagree:** if the timeline cannot hold the work, the plan says `stretch` and recommends extending time or cutting scope.
- **Refusals:** the chat will not predict salary or invent experience.

## Architecture

React 18 + Vite frontend (hand-built design system, SVG charts, SpeechSynthesis narration) and a FastAPI + Pydantic backend. The agent engine is **deterministic** — a curated rubric plus arithmetic — so the demo is reproducible, auditable, offline and free. The UI is shaped like an LLM agent loop (plan, tool calls, critic, reflection) so a real planner can be swapped in behind the same contract.

## Demo script (3 minutes)

1. Landing: "your skills in, a plan you can defend." Click **Run the sample profile**.
2. Watch the trace stream — point out `plan_critic` and the feasibility warning.
3. Dashboard: 46/100 → 92/100 projected, 8 gaps, 325 hours, 12-week plan. Note the `stretch` badge.
4. Gaps: open Classical ML — show the reason, the weight, the demand dots and the free resources.
5. Roadmap: show dated phases, the portfolio artefact per phase, the first-week checklist.
6. AI video: press play, let one scene narrate, then jump to the gaps scene. Export the script.
7. Explainability: show the formula and weights table. "You can challenge any number here."
8. Chat: ask "Is my timeline realistic?" — it answers from the analysis and cites the feasibility check.
9. What-if: drop hours to 5 and re-plan. The score, phases and verdict change. That is personalisation.

## What is next

- Calibrated skill assessments instead of self-reported levels.
- Live labour-market feed to replace the curated demand signal.
- Rendered MP4 export (today: storyboard + narration + script).
- LLM planner layered on top of the deterministic rubric, with validation against invented skills.
- Cohort mode for bootcamps: aggregate gap heatmaps across a class.

## Honest limitations

Curated rubric, not live market data. Coarse level labels. Linear weekly progress model. Ten roles, 68 skills. Storyboard video, not rendered footage. We state these in the product, not just in the pitch.
