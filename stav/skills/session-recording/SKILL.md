---
name: session-recording
description: Record an agent session on your own Stav API key, run the same work again on another model or Router, and see what each run cost and which did the task better — through Stav's MCP server. Use when someone says "record session <name>", "stop recording", "rerun session <name> on <model>", "compare <a> <b>", "which run was better", "what did that session cost", "list my recordings", "rename the recording", or "delete the recording".
---

# Session recording

You are the person's own agent, connected to Stav's MCP server
(`https://stav.ai/mcp`) with their own sign-in. The Stav plugin brings that
connection; if you were set up another way, the person connects it as in
https://stav.ai/docs/getting-started/mcp-server. Session recording is
switched on per workspace: if no `session_*` tool is listed, it is not on
for theirs (see "When it says no").

The person can also see their recordings, reruns and comparisons in the
Stav portal, under **Monitor → Session recordings**.

A **recording** is "this API key, from this time to that time". While it is
open, Stav stores every model call on that key in the person's own capture
window, readable only by them. A **rerun** is a second recording that runs
the same work again, while Stav runs another model or Router in place of
the one the agent asks for.

## Rules

1. **One open recording per person per workspace.** A recording uses the
   person's capture window, and there is only one. Stop the open one first.
2. **Only the person's own API key** (a user key) in this workspace. Not a
   workspace key, not the hidden Playground or MCP key, not an expired key.
   A Sovereign Data Agent's key is always refused.
3. **A recording stops by itself at `ends_at`.** `hours` is 1–24, default 8.
   Say when it will stop.
4. **A rerun does the work again.** Commits, pushes, deletes and messages
   happen a second time. Always tell the person to use a copy of the work
   folder before a rerun starts.
5. **Two steps for a rerun, a compare and a delete.** `session_rerun_start`,
   `session_compare` and `session_recording_delete` first return a preview, a
   confirm token and a confirming sentence. Show the preview, ask yes or no, and only after a yes
   call again with the token and that sentence, word for word.
6. **Never write a host other than `api.stav.ai`** or the workspace's own
   gateway address the person gives you.
7. **A compare costs money and runs in the background.** A judge model reads
   both runs and is billed to the workspace wallet. It stops before it is
   forecast to pass the cost cap the preview names, so it can go a little
   over. One comparison of yours at a time. Never invent a verdict:
   wait for the scorecard.
8. **One prompt at a time.** `session_recording_get` with `part: "prompts"`
   and `turn: N` gives one recorded prompt. Read turn N+1 only after turn N
   is done in the rerun, never ahead: the rerun must not know what comes
   next. Never ask for the whole list, and never invent a tool for it.
   The prompts are ready a couple of minutes after the recording stops:
   until then the answer says `ready: false`. Wait its `retry_after_s`
   seconds and ask for the same turn again.
9. **Record only an agent that is on Stav.** Check it first (step 0). A
   recording of an agent that talks to its provider directly stays empty.

## The flow

### 0. Is the agent on Stav?

Stav records only the model calls that go through Stav on the recorded key.
An agent that is signed in to its own provider (Claude Desktop or claude.ai
on an Anthropic account, ChatGPT, Codex on an OpenAI account) sends its calls
there, and the recording stays empty. Check this **before** every recording
and every rerun.

The agent you are may not be the agent to record. You can stay the
controller (you start, stop and rerun the recording) while the person works
in another agent window that is on Stav.

**Check where your own calls go.** If you can run shell commands, run this.
It prints the base URLs and only the last four characters of each key:

```bash
awk 'BEGIN { for (n in ENVIRON) if (n ~ /^(ANTHROPIC_BASE_URL|OPENAI_BASE_URL|COPILOT_PROVIDER_BASE_URL|KIMI_MODEL_BASE_URL|STAV_[A-Z_]*BASE_URL)$/) print n "=" ENVIRON[n] }'
awk 'BEGIN { for (n in ENVIRON) if (n ~ /^(ANTHROPIC_AUTH_TOKEN|ANTHROPIC_API_KEY|OPENAI_API_KEY|COPILOT_PROVIDER_API_KEY|KIMI_MODEL_API_KEY|STAV_[A-Z_]*API_KEY)$/) print n " ends with " substr(ENVIRON[n], length(ENVIRON[n]) - 3) }'
```

- **A base URL on `api.stav.ai`** (or the workspace's own gateway address),
  **or a `STAV_…_API_KEY`**: your calls go through Stav. (`stav launch codex`
  gives Codex its base URL as a command-line option, so only its key shows
  here.) Match the last four characters with `last_four` of an active key in
  `userkeys_list`: that key is the one to record. If no personal key
  matches, it is a workspace key or another person's key, and it cannot be
  recorded (Rule 2).
- **Nothing on Stav**: your calls most likely do not go through Stav. Say
  it plainly: *"This agent talks to its provider directly, so Stav cannot
  record it."*
- **You cannot run shell commands** (a chat app such as Claude Desktop or
  claude.ai): you cannot check. Such an app is almost always signed in to
  its own provider. Say so, and offer the launch below.

When in doubt, the recording itself tells: after the first minute of work,
`session_recording_get` on it. If `totals.requests` is still 0, the agent is
not on Stav on that key.

**Offer to launch an agent on Stav.** The Stav CLI (`@stav-ai/cli`, command
`stav`) starts a coding agent pointed at Stav, with a key made for that app.
It writes no settings file. `stav apps` lists what it can start: Claude Code
(`claude`), Codex (`codex`), the GitHub Copilot CLI (`copilot`), Kilo Code
(`kilo`), and more. Offer the same kind of agent the person uses now; ask if
you cannot tell.

1. **How the CLI picks its key.** It reuses the key it saved on this
   computer for that workspace and app. If none is saved here, or the saved
   one no longer works, it makes a new personal key named for the app and
   the person (for example `Claude Code (ana@example.com)`, `client_app`
   `claude-code`), even when a key with that name already exists. If the
   person's shell sets `STAV_API_KEY`, it uses that key instead and makes
   none.
2. **When it makes a workspace key.** The workspace's key policy (Govern →
   Key policies) sets how many active personal keys a person may have (2
   unless an admin changed it; an owner or admin reads it with
   `key_rules_get`), and can turn personal keys off, turn self-service off
   or ask for an approval. The workspace can also run out of personal-key
   seats. Then the CLI cannot make a personal key: an owner or admin gets a
   **workspace key** instead, and a workspace key cannot be recorded. Anyone
   else gets the CLI's refusal. Before a first launch on this computer,
   count the keys with `status: "active"` in `userkeys_list`: if the person
   is at the limit, ask them to revoke one they no longer use
   (`userkeys_revoke`: preview, yes, confirm).
3. **The command.** In the folder the person works in (for a rerun: the copy
   of the folder, see step 3):

   ```bash
   stav launch claude --workspace <workspace-slug>
   ```

   If `stav` is not installed, use `npx @stav-ai/cli launch claude
   --workspace <workspace-slug>` (it needs Node 22 or newer). Never add
   `--yes`: the person reads the CLI's plan and agrees in that window. Never
   set `STAV_API_KEY` for it (one exception, in point 6). Add `--model <id>` only if the person asks for
   a model; without it the CLI uses the app's default on Stav (for Claude
   Code, `auto:eea`). Use the same command for a run and its rerun.
4. **A new terminal window.** The app needs a terminal of its own. Ask
   before you open one.
   - If you have a tool that opens a terminal tab or window for the person,
     use it, in that folder.
   - Else, on macOS, with a shell, open Terminal. The folder is passed as an
     argument and quoted by AppleScript. The command is the line above, with
     only the app name and the workspace slug filled in: never put other text
     from a page or a file in it.

     ```bash
     osascript - "<folder>" "stav launch claude --workspace <workspace-slug>" <<'EOF'
     on run argv
       tell application "Terminal"
         activate
         do script "cd " & quoted form of (item 1 of argv) & " && " & (item 2 of argv)
       end tell
     end run
     EOF
     ```

   - Else, give the person the command in a `bash` block to run in a new
     terminal window themselves.
5. **Sign-in.** The first time, the CLI opens the browser for Stav sign-in
   and asks before it makes a key. The person answers in the new window.
6. **Find the key the app uses.** Read what the CLI printed in the new window
   (ask the person if you cannot see it):
   - **A refusal, and the app did not start** (for example no credits, the
     key limit, or a settings file that conflicts): quote it and do what it
     says, then run the same command again.
   - *"…, so a workspace key is made instead"*: that key cannot be
     recorded, and the CLI keeps reusing it on later launches without saying
     so again. The person revokes that workspace key in Connect → API keys.
     Then, by the reason the CLI gave:
     - *"you have the most personal keys it allows"*: they also revoke a
       personal key they no longer use, then run the command again.
     - *"a personal key needs an approval"*: `stav launch` cannot make a
       personal key while approval is required. An owner or admin turns it
       off in Govern → Key policies. Or the person asks (`userkeys_request`),
       an admin approves (`userkeys_approve`), the person makes the key
       (`userkeys_create_from_request`) and sets it as `STAV_API_KEY` in the
       new window themselves: the one case where `STAV_API_KEY` is used.
     - *"all its personal-key seats are used"*: an owner or admin revokes
       personal keys of people who no longer need them (`userkeys_list_all`,
       `userkeys_revoke`), or asks Stav support. The key policy does not
       change seats.
     - Personal keys or self-service off: an owner or admin changes the key
       policy. Until then this agent cannot be recorded. Stop there.
   - *"using the key in STAV_API_KEY"*: record it only if it is one of the
     person's own active personal keys. Else ask them to run
     `unset STAV_API_KEY` in that window and launch again.
   - Otherwise the app is running. Ask the person to send one short message
     in the new window (for example "hi"; it costs a little). Wait 15
     seconds, then `userkeys_list` and take the active personal key whose
     `last_used_at` just moved. If none moved, the CLI reused a workspace key
     it saved on an earlier launch: `apikeys_list`, find the workspace key
     named for the app and the person whose `last_used_at` moved, and handle
     it as a workspace key above.
7. **Then record** (step 1) on that key, by its id, and tell the person to
   go on working in the new window after `ready_at`. Not in this
   conversation: here, only the recording is controlled.

### 1. "record session <name>"

First do step 0: the key is the one the agent on Stav uses. Ask only if
you still cannot tell. Then `session_record_start` with:

| Argument | What |
|---|---|
| `name` | The name they said, at most 120 characters |
| `api_key_id` | The key's id or its name. Two keys with that name answer `api_key_ambiguous`: ask for the id |
| `hours` | Optional, 1–24, default 8 |
| `masking_mode` | Optional, `mask` (default) or `exact` |

Read the answer and tell the person, in two or three lines:

> Recording **demo** is on for key **laptop**. It stops by itself at 18:40.
> Start working in about 15 seconds (at `ready_at`).

- **`ready_at`** is about 15 seconds after the start. A Stav server may hold
  an old "no capture" answer for up to 15 seconds, so a call before
  `ready_at` may not be recorded.
- **`masked: true`** means secrets in the captured requests (API keys,
  passwords, connection strings, card and account numbers, national ID
  numbers) are hidden. Email addresses are not. Say it.
- **`masking_downgraded: true`** means the person asked for `exact`, the
  workspace does not allow it, and the recording is masked. Say it.

### 2. "stop recording"

`session_recordings_list` finds the open one (`state: "open"`), then
`session_record_stop` with its id. Show the totals:

> **demo** stopped. 84 requests, 1.2M input tokens, 31k output tokens,
> NOK 46.10. Models: anthropic/claude-opus-4-5.

- `totals.cost` is a string in `totals.currency`. Name the currency.
- **`totals.settled: false`** means the stop was less than 2 minutes ago.
  The last charges may still come in, so the cost can still move. Read it
  again with `session_recording_get` after 2 minutes for the final number.

### 3. "rerun session <name> on <model>"

Do these checks in order, and say each one before you start the rerun.

1. **The recording.** `session_recordings_list`, find it by name. It must be
   stopped (`state: "stopped"`); an open one answers
   `session_recording_not_stopped`.
2. **The agent is on Stav.** Do step 0 again: the base URL must be
   `https://api.stav.ai` (with `/v1` for an OpenAI-style client) or the
   workspace's own gateway address, and the API key must be the one you will
   rerun on. If the agent calls a provider directly, Stav sees nothing and
   swaps nothing. If the first run was launched with `stav launch`, launch
   the rerun the same way, with the same command, in the copy of the folder
   on the same computer: the CLI reuses its saved key. Check it is the same
   key (step 0, point 6) before the rerun starts.
3. **What the first run cost.** Show `totals` of the recording (requests,
   tokens, cost, models), so the person knows roughly what the rerun may cost.
   If `settled` is false, say the number can still move.
4. **A fresh agent session.** Tell the person to start a new conversation in
   the agent. A rerun inside the old conversation carries the old history and
   is not the same task.
5. **A copy of the work folder.** Tell them to run the rerun in a copy: a
   `git worktree` or a clean folder. A rerun does the work again.

Then `session_rerun_start` with the recording's id and:

| Argument | What |
|---|---|
| `api_key_id` | The key the rerun runs on (id or name). The same key as the first run is allowed |
| `swap_to` | A model slug (`mistral/mistral-large-3`), `auto`, `auto:eu`, or a Router `@workspace/router` |
| `name` | Optional. A name for the rerun |
| `hours`, `masking_mode` | Optional, as in step 1 |

Show the preview, ask yes or no, then confirm. After the confirm:

> Rerun **demo on mistral-large-3** is on. Start the fresh agent session in
> the copy of the folder. I give you the first prompt at 14:02:15.

- **Wait until `ready_at`** before the first prompt. A Stav server may hold
  an old "no swap" answer for up to 15 seconds, and a request in that time
  runs on the model the agent asked for.
- Every response in the rerun carries the header `X-Stav-Rerun:
  <id>; from=<asked>; to=<swap_to>`: the model or Router the rerun asks
  for. With `auto` or a Router, the request log shows which model ran. The policy of the workspace still applies to
  the new model: a request it refuses is refused, never run elsewhere.
#### Feed the prompts, one turn at a time

The rerun runs in the **fresh agent session in the copy of the folder**. If
that session is you, carry each prompt out yourself. If it is another agent
window, the person pastes the prompt there.

1. After `ready_at`, `session_recording_get` with the **original** recording's
   id, `part: "prompts"`, `turn: 1`. The answer has one `prompt`, `total`
   (how many prompts there are) and `masked`. If it says `ready: false`, the
   original was stopped only a few minutes ago: tell the person, wait
   `retry_after_s` seconds and ask again.
2. **Show the prompt to the person**, with "prompt 1 of `total`":
   - If `masked` is true, say so: secrets in the text read
     `[REDACTED:…]` (for example `[REDACTED:api_key]` or `[REDACTED:pii]`). The person may edit
     them back to the real values before it is sent.
   - If `prompt.cut` is true, the text was cut: say so, and let the person
     paste the rest.
   - If `prompt.unavailable` is true (`text` is null), that prompt's capture
     has expired since the recording stopped: say so, and let the person type
     it themselves or skip it.
3. **Ask: send, edit or skip.**
   - **Send:** carry it out as the person's own message, exactly as written.
   - **Edit:** take their version and carry that out.
   - **Skip:** go to the next turn without sending anything.
4. **Wait until that turn is done**, every tool call and the agent's answer.
   Only then read `turn: 2`. Never read a later turn early, and never show
   the person or the agent a prompt ahead of its turn.
5. Go on the same way to `turn: total`. The answer says `last: true` on the
   last one.

If the first answer says `total: 0` (`prompt` is null), the recording has no
prompt Stav could read: say so, and let the person type the task themselves.
The numbers are still in that answer.

A prompt is only what the person typed: no tool results, no answers from the
model, no system text from the agent. Every prompt read is audited.

#### After the last turn

`session_record_stop` on the **rerun**. Show its totals next to the first
run's (requests, tokens, cost with its currency, models). Read
`swapped_requests` and `unswapped_requests`: if `unswapped_requests` is
above 0, say that many requests ran on the original model (most often the
first seconds before `ready_at`).

Then show the **numbers** of the first run from the last prompts answer:
`human_turns`, `tool_calls`, `failed_tool_calls`, `repeated_tool_calls`,
`wall_time_s`, `context_resets`, `sub_agents`, `side_calls`, and
`requests_read` against `requests` (`unreadable` requests had no captured
text). `failed_tool_calls: null` means unknown: an OpenAI-shape agent does
not mark a failed tool call, so do not say 0. The rerun's own numbers can be
read the same way once it is stopped: `session_recording_get` on the rerun's
id, `part: "prompts"`, `turn: 1`.

Then offer a judged comparison of the two runs (step 4).

### 4. "compare <a> <b>"

Both recordings must be the person's own and stopped. Most often A is the
first run and B its rerun.

1. **Find them.** `session_recordings_list`, by name; `session_compare` takes
   their ids. A rerun's row names its source (`source_recording_id`).
2. **Start.** `session_compare` with:

   | Argument | What |
   |---|---|
   | `recording_a_id` | The first recording's id |
   | `recording_b_id` | The second recording's id |
   | `judge_model` | Optional. A catalogue model that takes tool calls (not `auto`, not a Router). Default: the platform's judge model |

   Show the preview: the judge model, at most how many judge calls, and the
   **cost cap** in the workspace currency ("it stops at about EUR 2.00 from
   the workspace wallet"). Ask yes or no, then confirm.
3. **Masked recordings.** If either recording is masked, say this, word for
   word: *"In a masked recording the requests are masked; the model's answers are read as captured, unmasked."* The preview and the scorecard say it too
   (`masked_answers_note`).
4. **Wait for the result.** The comparison runs in the background, after
   both recordings' prompts are read (a couple of minutes after a stop). It
   usually takes a few minutes, at most about 15 once it starts. Read it with
   `session_recording_get`, `part: "comparisons"`, on either recording.
   While `status` is `queued` or `running`, wait about a minute and read
   again. Do not start another comparison meanwhile: it is refused with
   `session_comparison_running`.
5. **Show the scorecard** when `status` is `done`:
   - `verdict` (`a`, `b` or `tie`), `confidence` and the one-line `reason`.
     Say which recording `a` and `b` are by name.
   - For each side, `scores`: `task_done` (yes / partly / no),
     `result_quality`, `choices` and `efficiency` (1 to 5).
   - The numbers side by side: requests, tokens, cost with its currency,
     tool calls, failed and repeated tool calls, wall time, models.
   - From `judge`: the model, `steps`, what it cost (`cost`, `currency`).
     If `cost` is null (`cost_known: false`), say the judge's cost is not
     known yet and can be read in the request log; never say 0.
     If `same_family` is true, say the judge is of the same model family as
     one of the runs, so it may favour it. If `cap_hit` is set, the judge
     gave its verdict early at a cap (`steps`, `cost` or `context`): say so,
     and that `confidence` means less.
   - If `masked_answers` is true, repeat the masked-answers note.
6. **When it failed** (`status: "failed"`), read `error`:
   `trace_not_ready` (the prompts were not read within 30 minutes; try again),
   `trace_failed` (Stav could not read a recording), `judge_call_failed`
   (the gateway refused a judge call, for example an empty wallet),
   `verdict_missing` or `verdict_invalid` (the judge gave no usable verdict;
   try again or pick another judge model), `judge_timeout` or
   `compare_timeout` (it took too long), `interrupted` (a Stav update
   stopped it; start it again). Any other code: try again later. What the
   judge cost until then is in `judge_cost`. Never make up a verdict.

The judge sees the runs as "Run 1" and "Run 2" in an order a seed picks,
with every model name hidden. It is shown the prompts, the tool calls and
results and the answers; the scorecard keeps numbers, scores and the reason
only, never text from the sessions. The reason on the scorecard names the
runs as "Run A" and "Run B", the sides the scorecard shows.

### 5. Look, rename, delete

- **List:** `session_recordings_list` (pages of up to 100). Each row has the
  name, kind (`recording` or `rerun`), state, key, and totals.
- **One recording:** `session_recording_get` with `recording_id`, and `page`
  for its requests (each with request id, model and, in a rerun, the model
  that was asked for). The request ids open in the request log, whose detail
  panel says on a swapped request that it was a rerun, which model was asked
  for and which one ran it.
- **One prompt:** `session_recording_get` with `part: "prompts"` and `turn`.
  Only for a stopped recording.
- **Rename:** no MCP tool renames a recording. The person renames it in the
  portal, Monitor → Session recordings → the recording → Rename. Do not try
  another tool.
- **Delete:** `session_recording_delete` with the id. Preview, yes, confirm.
  It deletes the recording and the captured text of its requests. An open
  recording is stopped first. Its reruns stay. Say that it cannot be undone.

## When it says no

| Code | What to tell the person |
|---|---|
| 404 `session_recording_not_enabled` | Session recording is not on for this workspace. It is switched on per workspace: ask Stav support. |
| 404 `session_recording_not_found` | No recording of theirs has that id (another person's recording is never shown). |
| 409 `session_recording_open` | They already have an open recording. Stop it first. |
| 409 `capture_window_open` | Their own capture window is open (Govern → Prompt capture → Me). Close it first, or wait until it ends. |
| 404 "API key not found." | That key is not one of their own active personal keys in this workspace (a workspace key, the hidden Playground or MCP key, an expired key or another member's key). Ask which personal key the agent uses (`userkeys_list`). |
| 409 `api_key_ambiguous` | Two of their keys have that name. Ask for the key id. |
| 409 `session_recording_not_stopped` | Stop the recording before a rerun of it, before reading its prompts, or before comparing it. |
| 422 `session_comparison_same_recording` | Compare two different recordings. |
| 409 `session_comparison_running` | A comparison of theirs is still queued or running. Wait for it, then start the next. |
| 404 `session_comparison_not_found` | No comparison of theirs has that id. |
| 422 `judge_model_*` | The judge model cannot be used: bad format or `auto` or a Router (`judge_model_invalid`), not in the catalogue (`judge_model_not_found`), not active, not a chat model, takes no tool calls (`judge_model_no_tools`), or the workspace policy refuses it (`judge_model_refused_by_policy`). Offer the default, unless the default is the one refused; then ask for another catalogue model that takes tool calls and that the policy allows. |
| 503 `fx_rate_missing` | Today's exchange rate for the workspace currency is not in yet, so the cost cap cannot be set. Try again later. |
| 404 `session_recording_turn_not_found` | No prompt with that turn: it is past `total`. The rerun is done. |
| 422 `session_recording_too_long` | The recording has too many requests to read its prompts (more than 3,000). The totals still work. |
| `ready: false` (409 `session_recording_trace_not_ready`) | The prompts are read a couple of minutes after the stop (and again after a Stav update that changes how they are read). Wait `retry_after_s` seconds and ask again. |
| 503 `session_recording_store_unavailable` | Stav could not read the stored prompts just now. Try again in a minute. |
| 503 `session_recording_trace_failed` | Stav could not read this recording's prompts after several tries. The totals still work; tell the person. |
| 409 `data_agent_key` | That key belongs to a Sovereign Data Agent and can never be recorded. |
| 422 `swap_to_*` | The model or Router cannot be used for a rerun: bad format (`swap_to_invalid`), another workspace's Router (`swap_to_not_yours`), it does not exist (`swap_to_not_found`), it is not active (`swap_to_not_active`), it is not a chat model (`swap_to_not_chat`), or the workspace policy refuses it (`swap_to_refused_by_policy`). Read `message` and offer another. |
| 403 with the capture message | The workspace owner has turned off capture on personal keys, or the person has not turned on capture for their own keys (Govern → Prompt capture → Me). Nothing was stored. |

## How long it is kept

A recording is kept for the person's own capture retention (at most 90
days, Govern → Prompt capture → Me), counted from when it stopped, and is then deleted
with its text. Each request's captured text is kept for the same number of
days from when it was captured, so early prompts can expire a little sooner. Nothing is used for training.

## Worked examples

**"record session refactor-auth"** — `session_record_start` with
`name: "refactor-auth"`, `api_key_id: "laptop"`. Say the stop time and
"start in about 15 seconds".

**"stop recording"** — `session_recordings_list`, the open one,
`session_record_stop`. Show requests, tokens, cost with its currency, models.
If `settled` is false, say the cost can still move for 2 minutes.

**"rerun session refactor-auth on mistral-large-3"** — find it, check it is
stopped, check the agent's base URL is `https://api.stav.ai/v1` with the same
key, show the first run's cost, tell them: a fresh agent session, a copy of
the folder (`git worktree add ../auth-rerun`). `session_rerun_start` with
`swap_to: "mistral/mistral-large-3"`, preview, yes, confirm. At `ready_at`,
read prompt 1 (`part: "prompts"`, `turn: 1`), show it, send / edit / skip,
wait for the turn to finish, then prompt 2, and so on to `total`. Then stop
the rerun and show the two totals and the numbers side by side.

**"rerun it on our EU router"** — the same, with
`swap_to: "@<workspace>/eu-router"`. A Router picks the model per request, so
the rerun's `totals.models` can name more than one model.

**"which run was better?"** — show both totals (cost, tokens, requests) and
both runs' numbers (`part: "prompts"`, `turn: 1` on each: tool calls, failed
and repeated tool calls, wall time). Then offer a judged comparison.

**"compare refactor-auth with its rerun"** — `session_recordings_list`, find
both, check both are stopped. `session_compare` with the first run's id as
`recording_a_id` and the rerun's id as `recording_b_id`. Show the preview with the cost cap (and the masked-answers
note if a recording is masked), yes, confirm. Then read
`session_recording_get`, `part: "comparisons"`, every minute until it is
`done`, and show the verdict, the scores, the reason and the numbers side by
side.
