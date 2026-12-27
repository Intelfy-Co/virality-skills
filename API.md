# NAAG Studio public API

## VFX library

The [VFX client](skills/intelfy-vfx/SKILL.md) uses `https://naagstudio.com/api/vfx/v1`. No sign-in or key is required. Searches, metadata and downloads share **10 requests per IP per rolling minute**. Respect `Retry-After` on HTTP 429. The [VFX API reference](skills/intelfy-vfx/references/api.md) covers filters, usage fields, checksums, runtime modules and download types.

```bash
curl "https://naagstudio.com/api/vfx/v1/search?q=glowing%20ice%20punch&limit=3"
curl "https://naagstudio.com/api/vfx/v1/effects/4709"
```

## Animation library

The [animation client](skills/roblox-animations/SKILL.md) uses `https://naagstudio.com/api/animations/v1`. No sign-in or key is required. Searches, details and downloads share **30 requests per IP per rolling minute**. Respect `Retry-After` on HTTP 429. The [animation API reference](skills/roblox-animations/references/api.md) covers filters, fields, checksums and file types.

```bash
curl "https://naagstudio.com/api/animations/v1/search?q=sword%20slash&rig=R6&limit=3"
curl "https://naagstudio.com/api/animations/v1/animations/katana_combo"
```

## Thumbnail API

Free and read-only, with no key or sign-in: `https://naagstudio.com/api/public`. Every answer is JSON, and CORS is open, so
it can be called from a browser.

## Limits

- 30 requests a minute from each address. Past that you get `429` with a `Retry-After` header (in seconds); wait
  that long and try again.
- Answers are cached for 10 minutes. The data changes weekly.
- Please don't scrape the whole library page by page. If you need more than the API gives, open an issue.

## `GET /api/public`

Says what the library holds:

```json
{
  "name": "NAAG Studio public API",
  "free": true,
  "signIn": false,
  "docs": "https://github.com/Intelfy-Co/virality-skills/blob/main/API.md",
  "limits": "30 requests a minute per address",
  "endpoints": { "...": "..." },
  "roblox": { "games": 7877, "images": 40491, "playersReadAt": "2026-12-10T16:21:12.814Z", "nextReadAt": "2026-12-12T18:00:00.000Z" }
}
```

## `GET /api/public/roblox/thumbnails`

Thumbnails or icons of top Roblox games, most players first.

| parameter | default | meaning |
|---|---|---|
| `q` | | Words that must each match the game's genre, subgenre or name, as whole words (singular or plural): `q=tower defense` |
| `genre` | | An exact Roblox genre or subgenre from `/roblox/genres`: `genre=Tycoon` |
| `kind` | `thumbnail` | `thumbnail` or `icon` |
| `first` | `1` | `1`: only each game's first thumbnail, the one players see first. `0`: any image in its gallery |
| `per` | `1` | With `first=0` or `live=0`: up to this many images per game (1–10) |
| `live` | `1` | `1`: only images still on the game. `0`: also images the game has since replaced |
| `sort` | `peak` | `peak` (most players seen while the image was live) or `visits` |
| `order` | `desc` | `desc` (biggest first) or `asc` (smallest first, useful for contrast) |
| `limit` | `24` | 1–100 |
| `offset` | `0` | For paging, up to 5,000. `next` in the answer has the next page's URL |

```bash
curl "https://naagstudio.com/api/public/roblox/thumbnails?q=ragdoll&limit=1"
```

```json
{
  "query": { "q": "ragdoll", "genre": "", "kind": "thumbnail", "first": true, "live": true, "per": 1,
             "sort": "peak", "order": "desc", "limit": 1, "offset": 0 },
  "total": 81,
  "next": "https://naagstudio.com/api/public/roblox/thumbnails?q=ragdoll&kind=thumbnail&first=1&live=1&per=1&sort=peak&order=desc&limit=1&offset=1",
  "images": [
    {
      "url": "https://tr.rbxcdn.com/180DAY-bf5a4f4843329351a933dea1dec1031f/768/432/Image/Webp/noFilter",
      "kind": "thumbnail",
      "position": 0,
      "size": "768x432",
      "live": true,
      "peakPlayers": 120900,
      "firstSeen": "2026-12-10T07:21:39.695Z",
      "lastSeen": "2026-12-10T07:21:39.695Z",
      "game": {
        "universeId": 10773618503,
        "placeId": 101277003916102,
        "name": "Hyper Realistic Ragdoll",
        "url": "https://www.roblox.com/games/101277003916102",
        "genre": "Physics Sim",
        "genreL1": "Simulation",
        "genreL2": "Physics Sim",
        "creator": "Emo Playworks",
        "visits": 178822160,
        "playing": 120900,
        "peakPlayers": 120900,
        "favorites": 501014,
        "likes": 155275,
        "dislikes": 13798,
        "likeRatio": 0.918,
        "maxPlayers": 1,
        "topLists": ["top-playing-now", "most-popular", "trending-in-simulation", "top-earning"]
      }
    }
  ],
  "docs": "https://github.com/Intelfy-Co/virality-skills/blob/main/API.md"
}
```

Fields:

- `url` is Roblox's own CDN address for the image, as WebP. Swap `/Webp/` for `/Png/` to get the same image as a PNG.
  Thumbnails are 768x432 and icons 512x512.
- `position` is the image's place in the game's gallery (0 is first). `live` says whether the image is still on the
  game.
- `peakPlayers` (on an image) is the most players the game was seen with while that image was live. On the game, it is
  the most seen overall. Players are read once a week, from Saturday 18:00 UTC, so this is a ballpark of a game's size,
  not its exact peak. Games whose players are mostly in Asia read low at that hour; their `visits` are the better
  guide.
- `playing` is the players online at the last read. `visits`, `favorites`, `likes` and `dislikes` are Roblox's totals
  at that read. `likeRatio` is likes / (likes + dislikes).
- `topLists` lists the Roblox top lists the game has been seen on.

## `GET /api/public/roblox/genres`

Roblox's genres and subgenres in the library, and how many games each has:

```json
{ "genres": [ { "genre": "Simulation", "subgenre": "Tycoon", "games": 1179 }, { "genre": "Action", "subgenre": null, "games": 39 } ] }
```

Pass a `subgenre` (or a `genre`) as `genre=` to `/roblox/thumbnails`.

## What's in the library

- **Games:** a game is in the library once it has been on a Roblox top list (not as an ad), has 1M+ visits, or has been
  seen with 1,000+ players online.
- **How games are found:** Roblox's explore lists for 24 countries on computer and phone, searches for about 160 genre
  words, and the other games of the studios behind library games.
- **Images:** each game's icon and every thumbnail in its gallery, listed again weekly. When a game replaces an image,
  the old one stays in the library with `live: false`.
- **Source:** Roblox's public, logged-out endpoints, read at a pace that respects Roblox's rate limits.

The images belong to the creators of those games. The API points to Roblox's own copies, for reference.
