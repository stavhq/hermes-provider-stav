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
