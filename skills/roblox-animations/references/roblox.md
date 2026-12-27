# Using the animations in Roblox

Each download is a `KeyframeSequence` with its loop setting, priority and markers already set.

## Test without uploading

Insert the `.rbxm` in ReplicatedStorage and play it in a playtest with a temporary ID. The ID only works in that Studio session, so never save it in the game.

    local provider = game:GetService("KeyframeSequenceProvider")
    local animation = Instance.new("Animation")
    animation.AnimationId = provider:RegisterKeyframeSequence(game.ReplicatedStorage.katana_combo)
    local track = character:FindFirstChildWhichIsA("Animator", true):LoadAnimation(animation)
    track:Play()

Remove the test copies when the uploaded versions are in place.

## Weapons and tools

`movesParts` lists the extra parts an animation moves and what each one joins to, such as `Weapon` joined to `Right Arm`. Roblox matches them by name, so the game's weapon needs a part called `Weapon` and a Motor6D whose `Part0` is the arm and `Part1` is the weapon.

    local joint = Instance.new("Motor6D")
    joint.Name = "Weapon"
    joint.Part0 = character["Right Arm"]
    joint.Part1 = weapon
    joint.C0 = CFrame.new(0, -1, 0) -- the hand; turn this until the grip matches the preview
    joint.Parent = joint.Part0

Keep the weapon unanchored, `Massless` and without collisions. A standard Tool joins its handle with a weld called RightGrip, which animations can't move. Replace that weld with the Motor6D while the animation set is in use. If `movesParts` is missing, the body still animates and the prop follows the hand it is attached to.

Gun animations also move `Mag` and `Slide`, both joined to `Gun`. Leave those joints out if the model has no separate magazine or slide.

New R15 characters use AnimationConstraint joints instead of Motor6D. The animations play on both. Don't search for or replace the character's own joints by class.

## Upload

The experience can only play animations owned by its own creator. For a group game, upload to the group. Uploading creates a permanent asset in that account, so get the user's approval for the list and the account first.

**In Studio**, run this in Edit mode, once per animation. Use the command bar or a connected Studio tool. It returns the new ID.

    local clip = game.ReplicatedStorage.katana_combo
    local ok, result = pcall(function()
        return game:GetService("AssetService"):CreatePlatformContentAsync(clip, Enum.AssetType.Animation, {
            Name = "Katana combo",
            CreatorId = 123456, -- the group ID. Leave out both creator lines for a personal game
            CreatorType = Enum.AssetCreatorType.Group,
        })
    end)
    print(ok and string.match(result.Uri, "^rbxassetid://%d+") or result.Code .. ": " .. result.Message)

`NotAllowed` means Studio hasn't been given permission to create assets. Tell the user, and don't try another route around it. For `RateLimited`, wait for `RetryAfter`.

**With Open Cloud**, for a Rojo project without Studio, use an API key with asset read and write access for that creator. Supply it only through `ROBLOX_OPEN_CLOUD_API_KEY`, never in chat, code or files.

    python3 scripts/upload_animation.py katana_combo --out "$HOME/.cache/naag/animations" --group "$GROUP_ID"

It uploads one animation and saves the result. Running it again resumes or returns the saved ID instead of uploading a second copy. If it says the submission is uncertain, check the Creator Dashboard first.

**By hand**, the user can select the inserted animation in Explorer and run the Studio code above in the command bar.

## Play

Load tracks once per character from its Animator. Play them on the owning client for players and on the server for NPCs. Both replicate.

- **Walk, run, jump, idle, climb and fall:** change the `AnimationId` values inside the character's Animate script. Match the run animation's speed to `WalkSpeed` with `track:AdjustSpeed()` if the feet slide.
- **Attacks, reloads and emotes:** keep the priority from the file, which puts attacks above movement. Stop the previous attack track before starting the next.
- **Animals and creatures:** insert the rig. It has an AnimationController and Animator, and it isn't a Humanoid character. Load tracks from that Animator, and move the model with the game's own movement code.
- **Loops:** `track.Looped` is already set. Stop a loop with `track:Stop(0.2)` for a short blend.

A combo with several `hit` markers fires the signal once for each. Use it to open the hit window on the client, and let the server decide what was hit.
