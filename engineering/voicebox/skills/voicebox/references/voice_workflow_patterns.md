# Voice Workflow Patterns

This reference answers exactly one decision: **when should an agent actually speak, versus just print text?**

Having a voice tool available is not a reason to use it on every turn. Audio is a high-interruption channel — it demands attention the instant it plays, unlike text the user reads on their own schedule. Treat `voicebox.speak` as a notification primitive, not a narration layer.

## Speak for: state changes the user isn't watching for

- **Long-running task completion** — a build, test suite, deploy, or migration that finishes while the user's attention is elsewhere. This is the canonical case: the value of voice is telling someone something happened without them needing to be looking at the screen.
- **A task that needs a human decision now** — a blocked step, an ambiguous choice, a failure that stops the pipeline. Speak the decision point, not the whole traceback.
- **Explicit user request** — "let me know when it's done," "read that back to me." Do exactly what was asked, nothing more elaborate.

## Don't speak for: anything the user is already reading

- **Routine turn-by-turn narration.** If the user is actively watching the terminal, speaking every step is redundant and, over a session, actively annoying — this is the auditory equivalent of a progress bar that also beeps on every percent.
- **Code, diffs, or structured data.** These are visual artifacts. Reading a diff aloud strips the information density that made it a diff in the first place; summarize the outcome instead ("3 files changed, tests pass") and let the user read the diff themselves.
- **Anything containing a secret.** See `security_and_setup.md` — `speak_summary.py` enforces this as a hard refusal, not a suggestion.
- **High-frequency events.** A CI pipeline with 40 steps does not need 40 spoken updates. Batch to milestones (started, blocked, finished) rather than speaking on every state transition.

## Shape the text for listening, not reading

Text written to be read and text written to be heard are different documents. Before calling `speak`, run the summary through `scripts/speak_summary.py`, which:

- Replaces code blocks with a spoken placeholder rather than reading syntax aloud
- Collapses markdown structure (headings, bold, links) into plain sentence flow
- Enforces a length ceiling (default 600 characters) — a spoken summary that runs 90 seconds has usually forgotten it's a notification, not a report

A good spoken summary answers "what happened and what, if anything, do I need to do" in one or two sentences. Everything else belongs in the text channel where the user can expand it on their own terms.

## Personality mode is a tone choice, not a default

`personality: true` routes the text through the voice profile's personality LLM before synthesis — it can rephrase, add flavor, or editorialize. That's appropriate for a deliberately chosen "voice of the project" experience the user opted into, and inappropriate for anything where the literal content matters (error messages, numbers, decisions). Default to `personality: false` (the tool's own default) unless the user has explicitly set up and asked for a personality voice.

## Interaction with per-client voice binding

Because Voicebox resolves voice by client_id when `profile` is omitted (see `mcp_tool_reference.md`), a single agent speaking on behalf of multiple logical contexts — say, one Claude Code session juggling two unrelated repos — will use the same bound voice for both unless `profile` is passed explicitly. That's usually fine (the notification is "an agent is telling you something," not "which agent"); pass `profile` explicitly only when the distinction is actually load-bearing for the user.

## Source authorities

- Nielsen Norman Group — "Interruption in Human-Computer Interaction" (notification design, cost of unsolicited interruption)
- Cooper, Reimann, Cronin — *About Face: The Essentials of Interaction Design* (modal vs. ambient notification patterns)
- W3C WCAG 2.2 — Success Criterion 1.4.2 (Audio Control) and general guidance on audio as a supplementary, not sole, information channel
- Nass & Brave — *Wired for Speech* (how listeners process synthesized voice differently from read text; brevity and pacing implications)
- Voicebox project — `docs.voicebox.sh` (personality-mode behavior, per-client binding resolution order)
- Raskin — *The Humane Interface* (modeless design; why frequent unsolicited interruptions erode trust in a notification channel)
