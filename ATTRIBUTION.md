# Sources and reuse
This project includes normalized numerical facts and model identifiers, not source-page prose, private promotions, images, logos or entire source dumps.

| Input | Role | Source and license |
|---|---|---|
| Cloudflare Workers AI | Provider published uncached text-input and generated text-output rates | [Official price table](https://developers.cloudflare.com/workers-ai/platform/pricing/) · Cloudflare and contributors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Transformations: select text-token pairs, normalize to USD per million, exclude other modalities. No endorsement. |
| models.dev model directory and its generated API | Catalog identifiers and reference prices, not the provider's own validation | [Source](https://github.com/anomalyco/models.dev) · [MIT notice](vendor/models-dev.LICENSE). |
| LiteLLM root pricing JSON | Secondary cross-check of exact model IDs, units and context tiers; not a provider price | [Exact root source](https://github.com/BerriAI/litellm/blob/main/model_prices_and_context_window.json) · [MIT notice and enterprise scope exception](vendor/litellm.LICENSE). No enterprise source or features included. |

StartupBot connection names are synthetic setup choices already displayed in the [public product](https://startupbot.ai/en/token-prices/). They are not customer connections, model entitlements or a promise every user can access an offer. No third-party account-level provider data or prose catalogs are republished. License changes and unexpected rights/source changes stop the collector pending review. Third-party marks belong to their owners.
