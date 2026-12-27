# Virality skills

Agent skills for analyzing Roblox gameplay, creating thumbnails, remixing game UI and adding animations and visual effects with [NAAG Studio](https://naagstudio.com). They work
in Claude Code and in any agent that reads Agent Skills (a folder with a `SKILL.md`).

| skill | what it does |
|---|---|
| [`roblox-thumbnails`](skills/roblox-thumbnails/SKILL.md) | Makes thumbnails and icons for a Roblox game. It searches the thumbnails of the most-played games in the game's niche, sums up what they do differently from the less-played ones, asks how you want the images made (a Gemini API key with Nano Banana Pro is recommended), then writes the briefs, generates the images, rejects the bad ones and exports upload-ready files. |
| [`roblox-ui-packs`](skills/roblox-ui-packs/SKILL.md) | Shows game UI previews, lets you pick a game and icon style, then builds editable layers in Figma. [Browse the public catalog](https://naagstudio.com/ui-library). |
| [`roblox-gameplay`](skills/roblox-gameplay/SKILL.md) | Extract a progression CSV from an MP4, tune a Roblox project and optionally playtest it in Studio or rbx-headless. |
| [`intelfy-vfx`](skills/intelfy-vfx/SKILL.md) | Search [6,100 effects](https://naagstudio.com/vfx/), preview motion, verify downloads and integrate a native model or flipbook into Roblox Studio or a Rojo project. |
| [`roblox-animations`](skills/roblox-animations/SKILL.md) | Search [846 animations](https://naagstudio.com/animations/) for R15, R6 and 21 animals and creatures, check the motion, then download, upload and connect them in a Roblox game. |

## Install

**Claude Code**, as a plugin:

```
/plugin marketplace add Intelfy-Co/virality-skills
/plugin install virality-skills@virality-skills
```

Try `/virality-skills:roblox-gameplay`, `/virality-skills:roblox-thumbnails`, `/virality-skills:intelfy-vfx`, `/virality-skills:roblox-animations` or `/virality-skills:roblox-ui-packs`.

**Updates.** All five skills check the public GitHub version on first use in a new task. They ask before installing a newer version and skip repeat prompts during revisions. An offline or failed check leaves the installed version in use. To check manually, run `python3 scripts/check_update.py` from the skill's folder.

**Older installs.** The checker first shipped with UI Packs in 0.6.0 and Thumbnails in 0.8.0. If your copy predates its checker, update the plugin once or refresh the entire copied skill folder to enable future checks.

**Claude Code**, as a personal skill:

```bash
git clone https://github.com/Intelfy-Co/virality-skills.git
mkdir -p ~/.claude/skills
cp -R virality-skills/skills/roblox-gameplay ~/.claude/skills/
cp -R virality-skills/skills/intelfy-vfx ~/.claude/skills/
cp -R virality-skills/skills/roblox-animations ~/.claude/skills/
cp -R virality-skills/skills/roblox-thumbnails ~/.claude/skills/
cp -R virality-skills/skills/roblox-ui-packs ~/.claude/skills/
```

**Other agents:** copy the desired folder from `skills/` to wherever your agent loads skills from.

## Add effects to a Roblox game

Try `/virality-skills:intelfy-vfx Find a frost punch, show the clean preview and wire it to my punch animation marker.` For a personal installation use `/intelfy-vfx` or `$intelfy-vfx`. The scripts need Python 3.10+ and use the standard library.

From `skills/intelfy-vfx`, search by gameplay intent, choose an effect and download its files to a private cache.

```bash
python3 scripts/vfx.py search "glowing ice punch" --limit 3
python3 scripts/vfx.py fetch 4709 --asset flipbook clean luau --out "$HOME/.cache/intelfy/4709"
```

The [VFX API](skills/intelfy-vfx/references/api.md) requires no account or API key. Each IP has 10 requests per rolling minute across all endpoints. Searches send the effect description and filters to NAAG Studio. Use generic descriptions and leave private project details out. Requests identify the skill version. To omit optional category reporting set `INTELFY_VFX_SEARCH_CONTEXT=0`.

For native 3D, search with `--format native3d` and fetch `--asset model`. Insert the verified model in ReplicatedStorage and use the returned preset. For flipbooks, use the verified PNG with an existing Roblox Image ID or import it under the experience owner. Follow the [Studio and Rojo instructions](skills/intelfy-vfx/references/roblox.md) to install the Luau modules and trigger the effect. Downloading an effect never publishes a Roblox asset.

## Add animations to a Roblox game

Try `/virality-skills:roblox-animations Give my R6 sword a three-hit combo and play a sound on each hit.` For a personal installation use `/roblox-animations` or `$roblox-animations`. The scripts need Python 3.10+ and use the standard library.

From `skills/roblox-animations`, search for a move, look at its preview image and download it.

```bash
python3 scripts/animations.py search "sword combo" --rig R6 --limit 3
python3 scripts/animations.py fetch katana_combo --asset preview model --out "$HOME/.cache/naag/animations"
```

The [animation API](skills/roblox-animations/references/api.md) requires no account or key and allows 30 requests per minute per IP. Searches send the words and filters to NAAG Studio, so describe the move and leave project details out. To omit optional category reporting set `NAAG_ANIMATION_SEARCH_CONTEXT=0`.

The agent can play an animation in Studio before anything is uploaded. Your game needs its own uploaded copy, and the skill asks before uploading one to your account or group. Weapons, tools and other props aren't included. The [Roblox guide](skills/roblox-animations/references/roblox.md) covers attaching your own.

## Analyze gameplay

Use **`/roblox-gameplay`** with a personal installation. Claude Code adds the plugin namespace for plugin installs, so use `/virality-skills:roblox-gameplay` there. The scripts require Python 3.10 or later and use the standard library.

- `/roblox-gameplay Balance my game.`
- `/roblox-gameplay Check my Discord access without uploading a video.`
- `/roblox-gameplay Analyze my MP4 and export the progression CSV.`
- `/roblox-gameplay Fit my project to this CSV and test three strategies in Roblox Studio.`

Record yourself playing a game whose progression you want to follow. The skill uses the timing of purchases, upgrades, and unlocks in that recording to tune the pacing of your own game. Choose whether to **use the NAAG Studio API (recommended)** or **analyze locally** with a model on your computer. The skill only looks up saved recordings or curves when you explicitly request them and have access.

For the API, [join NAAG Studio Developers](https://discord.gg/dSPnVfYxam) and [sign in with Discord](https://naagstudio.com/game-progression/). Choose either upload path.

- **In chat**, attach the MP4 or provide its path and the Roblox game link. When prompted, open [API access](https://naagstudio.com/game-progression/#api), click **Create token** → **Copy**, and paste the NAAG Studio token into your private skill chat. Anyone with that token can submit videos and read your results until it expires or you revoke it.
- **On the website**, [upload the MP4](https://naagstudio.com/game-progression/#upload) with its Roblox game link and share the resulting CSV with the skill. No token is required in chat.

Each Discord member can submit two videos in any 24 hours across the website and API. Videos count when queued, even if analysis fails.

NAAG Studio may keep your full video and any uploaded data indefinitely to train and improve our tools. We send sampled frames to a third-party AI service for analysis. Read the [Privacy Policy](https://naagstudio.com/privacy) before uploading. Choose local analysis to keep your recording on your device. Member results are in [My recordings](https://naagstudio.com/game-progression/#mine).

You can also use a local CSV or approve your own video model and budget. The skill asks before switching providers or running simulations. It uses Studio by default for approved playtests, or rbx-headless on request.

## Remix a game UI

**Temporarily unavailable.** The NAAG Studio UI pack library is offline for now, and the skill no longer includes a copy of the packs. Its scripts print a short notice instead of results.

Try asking “Make an equipment shop for my Roblox game.” The agent shows UI assets from up to three relevant games. Pick a number or [browse the full UI catalog](https://naagstudio.com/ui-library) and paste a game link. You’ll see that game’s **Simple** and **Refined** icons side by side. Pick a style and the agent builds the screen with those icons in Figma. If you already know the game and style, include both in your request.

For best results, [connect Figma](https://developers.figma.com/docs/figma-mcp-server/remote-server-installation/) so the agent can build editable layers and check the rendered screen. The skill asks before switching to a local draft if Figma editing is unavailable. You can still browse and download packs without connecting.

The artwork in these packs is our own, created by NAAG Studio and inspired by the games listed. These are independent designs. The games and their creators do not sponsor or endorse these packs.

[Browse the UI packs](https://naagstudio.com/ui-packs/) or use the public [game index](https://naagstudio.com/ui-packs/games.json). No account or key is required.
Run `python3 scripts/packs.py --list` from the skill directory to list available games.
To try the picker, run `python3 scripts/games.py "shop" --out ./games` and open `games/index.html`. For the second game run `python3 scripts/icons.py --games ./games/games.json --pick 2 --out ./icons`. If you already have a game in mind, start with `python3 scripts/icons.py "Build a Bakery" --out ./icons`. Open `icons/index.html`, then run `python3 scripts/packs.py --choices ./icons/choices.json --pick 2 --out ./selected` for Refined or use `--pick 1` for Simple. The [skill guide](skills/roblox-ui-packs/SKILL.md) shows how to add the selected cart to a purchase panel.

Online gallery requests include the skill version and, once per search, a standard UI type such as “daily reward” and the result offset when recognized. NAAG Studio records these requests to improve the library. The skill keeps the actual brief and custom search text local. Set `INTELFY_UI_SEARCH_CONTEXT=0` to omit search categories.

**Restricted terminal?** The scripts need the live library and print the unavailable notice when it can't be reached. Editing in Figma requires a Figma connection.

For a direct pack download and remix, use the commands below. If you already downloaded a pack, extract its ZIP into an empty folder and run only the remix command with that folder.
The scripts use Python 3.9 or later and the standard library.

```bash
cd skills/roblox-ui-packs
python3 scripts/packs.py "Steal An Egg" --pack gameplay-icons-buttons --out ./egg-hud
python3 scripts/remix.py ./egg-hud --part shop --text shop.label=Store --out ./store.js
```

The output is Figma Plugin API code. An agent with Figma editing access can run it to create a new frame.
Use `--part` to pick controls, `--text` to change labels and `--color` to swap a palette.
See the [skill guide](skills/roblox-ui-packs/SKILL.md) for selecting groups and swapping artwork.

## Thumbnail requirements

- Python 3.9 or later. The scripts use only the standard library.
- Pillow, optionally, for contact sheets and 1920x1080 exports: `python3 -m pip install pillow`.
- To generate images, a Google Gemini API key from [AI Studio](https://aistudio.google.com/apikey) (Google bills per
  image), or another image tool your agent can use. Set the key in your own shell with `export GEMINI_API_KEY=...`
  rather than pasting it into a chat. Without a key, the skill can still write the briefs for you to generate.

## The free thumbnail API

The thumbnail skill is built on a public, read-only API over a library of the icons and thumbnails of Roblox's top games. It
holds about 7,900 games and 40,000 images, and each game's players are read every week. There's no key and no
sign-in:

```bash
curl "https://naagstudio.com/api/public/roblox/thumbnails?q=tycoon&limit=5"
```

It allows 30 requests a minute per address. See [API.md](API.md) for every option and field.

## How the thumbnail advice was made

[`what-works.md`](skills/roblox-thumbnails/reference/what-works.md) has the findings. They come from comparing the
thumbnails of the most-played Roblox games in each genre with the less-played games in the same genre: 7,882 games
and 15,673 images, December 2026. For example, 12.9% of bottom-quarter thumbnails write a genre word like TYCOON on
the image, against 2.0% of the top 10%.

## License

The code in this repository is MIT licensed. The thumbnails the API points to belong to the creators of those games. Use them to learn what works in a
genre, not as material for your own.
