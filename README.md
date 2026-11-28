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

Each of the nine packs carries 242 lines: the player's own labels and menus, every sidebar and subtitles card, the window's tooltips and transport labels, and all twenty stops of the first-launch tour (its title, its one-line note, and the narration the caption prints word for word). The key must match the English the player is written in exactly - an ellipsis, a hyphen and a dash are three different characters - so copy the key from an existing line rather than retyping it.

## The ten shipped languages

| id | language |
| -- | -------- |
| `en` | English (empty on purpose: the interface is written in it) |
| `zh` | Chinese (Mandarin) |
| `hi` | Hindi |
| `es` | Spanish |
| `fr` | French |
| `ar` | Arabic |
| `bn` | Bengali |
| `pt` | Portuguese |
| `ru` | Russian |
| `ur` | Urdu |

## How the player uses them

- Every pack also ships inside the player, so the interface works with no network.
- A language is chosen from the Windows display language on the first launch, and remembered in the settings after that.
- **Preferences** (right-click menu) changes it, and its *Download or update this pack* button fetches the copy from here into `%LOCALAPPDATA%\SavitarPlayer\languages\`.
- A JSON file dropped in that folder by hand wins over both the embedded and the downloaded copy, which is the quickest way to try a wording.

## Improving a translation

Edit the file, keep the keys untouched, and open a pull request. The tour's captions are translated the same way - their English text is the key.
