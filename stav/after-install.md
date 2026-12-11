Stav provider installed.

1. Save your key (create one at https://stav.ai/app/connect/api-keys). This
   writes it to the active profile's `.env`:

   ```
   hermes config set STAV_API_KEY <your key>
   ```

2. Pick a model: run `hermes model` and choose **Stav**, or launch with

   ```
   hermes --provider stav -m zai-org/glm-5-2
   ```

   The picker lists the chat models your key may use, inside your workspace
   policy (for example EU or EEA only). `auto` lets Stav's Smart Router pick a
   model for each request.

3. Optional: add the Stav MCP server and the Stav skills. They manage your
   workspace from Hermes (keys, spend caps, Routers, the workspace policy,
   finding a model). Hermes does not let a model-provider plugin add them
   itself, so run these once:

   ```
   hermes config set mcp_servers.stav '{url: "https://stav.ai/mcp", auth: oauth, trust: untrusted}'
   hermes mcp login stav
   hermes config set skills.external_dirs '["~/.hermes/plugins/stav/skills"]'
   ```

   The MCP server signs you in to Stav in your browser (OAuth); no key goes
   in the config. `trust: untrusted` makes Hermes ask you before each call to
   a Stav tool, because some tools change your workspace (revoke keys, delete
   recordings, run billed reruns, change Routers or the policy).
   The skills come with this plugin, in its `skills/` folder: `plugins/stav/skills`
   inside the active profile's `HERMES_HOME`. The command above is for the
   default profile (`~/.hermes`); for a named profile, use
   `hermes -p <name> config set skills.external_dirs '["~/.hermes/profiles/<name>/plugins/stav/skills"]'`.
   If `skills.external_dirs` already lists folders, add this one to the list.
