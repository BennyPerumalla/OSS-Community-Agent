# Environment file

All settings live in one `.env` file in the project root. The demo works without it.

```bash
cp .env.example .env
```

[`.env.example`](../../.env.example) describes every setting. Fill in only what you need:

- **Written replies:** set `LLM_PROVIDER` and that provider's key. [Groq](https://console.groq.com/keys) and [OpenAI](https://platform.openai.com/api-keys) issue keys on their sites. Without one, drafts quote the docs.
- **Reddit scanning and posting:** create a "script" app on [Reddit's app page](https://www.reddit.com/prefs/apps) and fill in the four `REDDIT_` values.
- **Live posting:** set `DRY_RUN=false`. Every reply still needs a maintainer's approval.

`.env` is ignored by Git. Never commit it.
