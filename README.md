# YourFitnessCode public content feed

A read-only content sync for the YourFitnessCode fitness application. The feed contains eligible public MAX posts, their categories, and source links. No account credentials, analytics data, private chats, user identifiers, or workout logs are published.

The workflow is disabled for scheduled publishing until the repository variable ENABLE_SYNC is explicitly set to true. A manual run defaults to preview mode (no Pages deployment). Credentials and channel IDs are received exclusively through Actions secrets.

Run tests locally with `python3 -m unittest -v test_feed`.

Reference: https://dev.max.ru/docs-api/methods/GET/messages
