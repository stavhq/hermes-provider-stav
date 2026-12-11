# hermes-provider-stav

[Stav](https://stav.ai) as a native model provider for
[Hermes Agent](https://github.com/NousResearch/hermes-agent).

Stav is an EU AI gateway with an OpenAI-compatible API. Your workspace policy
decides where requests may run (the EU, the EEA or one country), and Stav sends
each request to a provider inside it.

```bash
hermes plugins install stavhq/hermes-provider-stav#stav
hermes plugins enable stav
hermes config set STAV_API_KEY <your key>   # https://stav.ai/app/connect/api-keys
hermes --provider stav -m zai-org/glm-5-2
```

Or run `hermes model` and pick **Stav**.

## What you get

| | |
|---|---|
| **Model picker** | The chat models with tool calling that your key may use, read from Stav's `GET /v1/models`. Models your workspace policy rules out are not listed. `auto` (Stav's [Smart Router](https://stav.ai/docs/concepts/smart-router)) comes first. |
| **Reasoning** | `/reasoning` and `agent.reasoning_effort` are sent as `reasoning_effort` (`none` … `max`; `ultra` becomes `max`), only to models Stav marks as able to reason. Stav translates the level for the provider that serves the request. With no level set, the model's own default applies. |
| **Context** | The context window comes from the same listing: the smallest window among the providers your key can be routed to, so compression starts in time. |

## Stav MCP server and skills

The [Stav MCP server](https://stav.ai/docs) manages your workspace from
Hermes: API keys, spend caps, Routers, the workspace policy, finding a model.
This plugin also carries the Stav skills (`stav/skills/`), which guide those
tasks. Hermes does not let a model-provider plugin add an MCP server or skills
from code, so add them once with:

```bash
hermes config set mcp_servers.stav '{url: "https://stav.ai/mcp", auth: oauth, trust: untrusted}'
hermes mcp login stav   # signs in to Stav in your browser (OAuth); no key in the config
hermes config set skills.external_dirs '["~/.hermes/plugins/stav/skills"]'
```

`trust: untrusted` makes Hermes ask you before each call to a Stav tool. Some
tools change your workspace: they revoke keys, delete recordings, run billed
reruns, create Routers or change the workspace policy. Stav also shows a
preview before such a change, but that is not a Hermes approval.

The skills folder is `plugins/stav/skills` inside the active profile's
`HERMES_HOME`. The command above is for the default profile (`~/.hermes`).
For a named profile, give that profile's folder, for example
`hermes -p work config set skills.external_dirs '["~/.hermes/profiles/work/plugins/stav/skills"]'`.
If `skills.external_dirs` already lists folders, add this one to the list.
The skills are edited in Stav's own repository and copied here by a pull
request on each release; do not edit them in this repository.

## Configuration

| Variable | |
|---|---|
| `STAV_API_KEY` | Required. Create it on [API keys](https://stav.ai/app/connect/api-keys). |
| `STAV_BASE_URL` | Optional. Defaults to `https://api.stav.ai/v1`. |

Set them with `hermes config set`, which writes the active profile's `.env`.

## Data disclosure

Prompts, tool calls and your `STAV_API_KEY` are sent to `api.stav.ai` (or
`STAV_BASE_URL`). Stav forwards each request to an inference provider your
workspace policy allows; which one served it is in your request log. The plugin
also reads `GET /v1/models` with your key, sending the User-Agent
`hermes-provider-stav/<version>`. That request follows no redirects, so the key
is never sent to another host. It sends no other headers and no telemetry.

## Development

```bash
python -m unittest discover -s tests   # offline; stubs the Hermes runtime
ruff check stav tests && ruff format --check stav tests
hermes plugins validate ./stav
```

## License

MIT
