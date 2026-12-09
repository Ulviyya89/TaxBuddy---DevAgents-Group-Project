---
name: new-skill
description: >-
  Creates a new agent skill in .claude/skills/ with a trigger description that
  fires at the right moments. Use when the user says "create a skill", "turn this
  into a skill", "make the agent always do this", or when the same multi-step
  procedure has now been performed twice and should be captured.
---

# Author a New Skill

Skills are how this template grows its own automation. This skill exists because the
hard part (writing a `description` that fires at the right moments and only those)
is a craft with rules.

## Procedure

1. **Confirm it should be a skill.** A skill is a *procedure applied when the task
   matches*: auto-triggered by Claude, typed as `/name`, or both (slash commands are
   skills now). If it's tool-agnostic human-invoked guidance → `ai/prompts/`. A
   verification gate → `ai/checklists/`. Always-on behavior → `AGENTS.md`. One skill
   = one capability: split anything with "and also" in its purpose.
2. **Create the folder**: `.claude/skills/<kebab-name>/`, named after the outcome
   (verb-noun: `write-adr`, `retrain-classifier`). Copy `ai/templates/skill.md` to `SKILL.md`
   inside it.
3. **Write the `description` first**: it is the only part loaded until the skill
   fires, so it carries the entire triggering decision:
   - say what it does, then when to use it, in the third person: "Records a decision
     as an ADR. Use when…", not "I can help…" or "A skill for…"
   - lead with the key use case and include the literal words a matching request
     would contain. Keep it under 1,024 characters (longer listings get cut short)
   - name the negative space if confusable with another skill ("for X, for Y use Z")
   - extra trigger phrases can go in `when_to_use`, which is appended to it
   - only write down what Claude couldn't work out on its own: the body costs
     context every time the skill fires
4. **Pick the invocation control** (frontmatter, all optional):
   - side effects or timing the human should own (deploy, commit, release) →
     `disable-model-invocation: true`: only a typed `/name` runs it
   - background knowledge that isn't an action → `user-invocable: false`
   - heavy research or verification that would fill the main context →
     `context: fork` (add `agent: Explore` for read-only exploration)
   - only relevant to some files → `paths:` globs, so it loads when Claude works
     with matching files
   - commands the procedure always needs → `allowed-tools` (e.g.
     `Bash(git diff *)`) so they run without prompts. A `` !`cmd` `` line injects
     the command's live output before Claude reads the body. `$ARGUMENTS` receives
     what was typed after `/name`.
5. **Write the body** as a briefing to a competent stranger: numbered steps with real
   repo paths and commands, a checkable definition of done, links to `ai/context/`
   instead of restating conventions (duplicated rules drift).
6. **Add supporting files** (scripts, reference docs) in the same folder and link
   them directly from `SKILL.md`, one level deep: they're only read when the skill
   fires, so they're context-cheap. Keep `SKILL.md` under 500 lines. Prefer a script
   Claude runs over code Claude has to regenerate each time.
7. **Test the trigger.** Write 2 to 3 realistic requests that *should* fire it and one
   nearby request that *shouldn't*. Check the description alone decides all of them
   correctly. Fix the description, not the requests. Then run one real request in a
   fresh session with and without the skill to confirm the output actually improves.
   For a `/name`-only skill, confirm `disable-model-invocation: true` is set instead.
   Later, `/skill-doctor` shows skills that never fire.

## Definition of done

- [ ] `SKILL.md` exists with frontmatter `name` matching the folder
- [ ] Description says what + when and passes the fire / don't-fire test from step 7
- [ ] Body references real paths. No conventions duplicated from `ai/context/`
