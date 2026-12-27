# Animation API

`https://naagstudio.com/api/animations/v1` is read-only and needs no key or login. Each IP has 30 requests per rolling 60 seconds across every route, including files. Read `X-RateLimit-Remaining`. On HTTP 429 wait the number of seconds in `Retry-After`.

- `GET /search?q=sword%20slash&rig=R6&limit=8` returns `total`, `offset`, `exact` and `results`. Filters are `rig`, `section`, `marker` and `loop` (true or false). Page with `limit` (1–50) and `offset`. An empty `q` lists everything that passes the filters.
- `GET /facets` lists every section, rig and marker name with its count, and the link to the full pack.
- `GET /animations/r15_sprint` returns one animation with its files.
- `GET /animations/r15_sprint/files/model` downloads the `.rbxm`. The other files are `preview` for every animation and `rig` for animals and creatures.

A result has `id`, `name`, `section`, `group`, `rig`, `seconds`, `loop`, `markers` (name and time), `page` and `url`. The detail adds `movesParts` and `assets`, where each file has a relative `url`, `sha256`, `bytes` and `filename`. Join the URL to `https://naagstudio.com` and check the digest.

`exact` is false when no animation matches every word. The results are then the ones that match the most words.

HTTP 400 means an unknown filter or value. HTTP 404 means an unknown animation or file.

## What requests contain

`scripts/animations.py` identifies itself as `NAAG-Animations/<version>`. A search sends its words and filters, because the API needs them to rank results. NAAG Studio's usage report counts requests and doesn't record the search words. A search can carry `X-NAAG-Animation-Category`, one word from a fixed list such as `sword` or `dance`. Set `NAAG_ANIMATION_SEARCH_CONTEXT=0` to leave it out. No separate analytics request is made. The update check only reads the public GitHub manifest.
