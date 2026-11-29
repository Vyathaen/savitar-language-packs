# Savitar Player language packs

JSON only: one file per language under `packs/`. There is no code in this repository, and the player never needs a token to read it - it fetches a raw file from `main`.

## What a pack is

A pack maps the English the player is written in to another language. It is a flat table, English on the left, translation on the right:

```json
{
  "id": "fr",
  "name": "Français",
  "english": "French",
  "strings": {
    "Preferences…": "Préférences…",
    "Downloading {0}…": "Téléchargement de {0}…"
  }
}
```

- `id`: two-letter code, and the file name (`packs/fr.json`).
- `name`: what the language calls itself, shown in the list.
- `english`: the English name of the language.
- `strings`: English text as the key, the translation as the value.

A line a pack does not carry is simply left in English, so a half-finished pack is still usable. Keep `{0}`-style placeholders exactly as they are: they are filled in by the player.

Each pack carries the player's 402 strings - 413 in `es`, `fr` and `pt`, 406 in `bg`, `de` and `ru` - covering its own labels and menus, every sidebar and subtitles card, the Preferences tabs and their ABOUT card, the window's tooltips and transport labels, and all twenty stops of the first-launch tour (its title, its one-line note, and the narration the caption prints word for word). The key must match the English the player is written in exactly - an ellipsis, a hyphen and a dash are three different characters - so copy the key from an existing line rather than retyping it.

## `packs/manifest.json`

```json
{
  "packs": {
    "fr": "<sha256 of packs/fr.json>"
  }
}
```

The player hashes the file it downloads against this manifest before it parses it, and **discards a pack whose hash does not match**. So the manifest is not optional paperwork: edit a pack without regenerating it and that language stops installing, with the download reporting a mismatch.

**Every commit that touches a `packs/*.json` must update `packs/manifest.json` in the same commit.** It is generated from this folder, never by hand:

```
uv run python ../SavitarPlayer/bench/pack-languages.py --packs packs --out packs/manifest.json
uv run python ../SavitarPlayer/bench/pack-languages.py --packs packs --check packs/manifest.json
```

The second form is the check: it names every pack whose hash or presence disagrees with the manifest and exits non-zero. Run it before pushing. The hash is over the file's exact bytes, so line endings and a trailing newline are part of it; a `packs/manifest.json` copied from somewhere else, or generated from different copies of the files, will not match. Keys other than pack ids belong outside `"packs"`.

## The shipped packs

| id | language |
| -- | -------- |
| `ar` | Arabic |
| `bg` | Bulgarian |
| `bn` | Bengali |
| `de` | German |
| `es` | Spanish |
| `fr` | French |
| `hi` | Hindi |
| `pl` | Polish |
| `pt` | Portuguese |
| `ru` | Russian |
| `ur` | Urdu |
| `zh` | Chinese (Mandarin) |

English has no pack here: the interface is written in it, and the copy inside the player is empty on purpose.

## How the player uses them

- Every pack also ships inside the player, so the interface works with no network.
- A language is chosen from the Windows display language on the first launch, and remembered in the settings after that.
- **Preferences** (right-click menu) changes it, and its *Download or update this pack* button fetches the copy from here into `%LOCALAPPDATA%\SavitarPlayer\languages\`.
- A downloaded copy **wins over the one inside the player**, so a correction here reaches an existing install only on its next download - and a copy placed in that folder by hand wins over both, which is the quickest way to try a wording.

## Improving a translation

Edit the file, keep the keys untouched, regenerate the manifest, and open a pull request. The tour's captions are translated the same way - their English text is the key. Before the push, `python check-manifest.py` (or the hook below) has to pass, because the player refuses a pack whose hash does not match the manifest.

## Two ways a change gets rejected

Both exist because of the one failure this repository can cause silently: the player
hashes the exact bytes it downloaded against `packs/manifest.json` and **discards the
pack when they disagree**. A correction pushed without a regenerated manifest does not
fall back to the old text - that language simply stops updating, reporting a mismatch,
until someone notices.

- **CI** (`.github/workflows/manifest.yml`) runs `check-manifest.py` on every push to
  `main` and on every pull request. It fails on a pack that is missing from the
  manifest, a manifest entry with no pack, a file whose `id` does not match its name,
  and a repository where `.gitattributes` has lost `*.json -text` (without it, line
  endings are rewritten on checkout and the hashes describe a file nobody downloads).
- **A pre-push hook** runs the same script before the push leaves the machine.
  Install it once per clone: `git config core.hooksPath .githooks`. On Windows, git
  needs the hook to keep its executable bit, which it already has in the index.

The manifest itself is generated in the player repository, which is not public -
`check-manifest.py` here is the half that only needs to agree with it: same bytes,
same lowercase hex, same rule in both directions.
