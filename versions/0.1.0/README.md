# WhipDagger 0.1.0

A bullwhip for The Killing Antidote: about 3.5 m of black braided leather, an extra weapon that replaces none of the
game's. Only the tip hits hard, so distance matters. Right click throws the lash around a zombie's neck and yanks it to
Jodi; while it staggers, a left click finishes it with a dagger that snaps out of the pommel.

![Jodi holds the whip, the cord coiled at her feet](screenshots/01-whip-in-hand-from-behind.jpg)

| | |
|---|---|
| ![The cord lying in loops](screenshots/02-cord-lying-in-loops.jpg) | ![The cord around her feet](screenshots/03-cord-around-her-feet.jpg) |
| ![The braided handle](screenshots/04-braided-handle-close-up.jpg) | ![The pommel with the dagger slot](screenshots/05-pommel-with-the-dagger-slot.jpg) |

## How it plays

![Throw, yank and the dagger finish](screenshots/07-throw-yank-and-dagger-finish.gif)

| | |
|---|---|
| ![A lash, then the throw](screenshots/08-lash-then-throw-at-dusk.gif) | ![The dagger finish up close](screenshots/09-dagger-finish-close-up.gif) |


- **Left click:** the lash. Jodi winds up over her shoulder, the cord rolls out and cracks in front of her. Only the tip hits hard
  (about 2.5–3.8 m from her); closer the cord hits weakly, further it misses.
- **Right click:** the throw. A zombie in reach (up to 3.5 m) gets the cord wrapped round its neck and is yanked to Jodi; it staggers
  for a moment.
- **Left click while it staggers:** a dagger snaps out of the pommel and Jodi finishes it with the game's dagger execution.
  Big enemies (with **Wrap big enemies** on) have no execution of the game: Jodi stabs them twice, the second stab kills.
- **Caught by a zombie:** with the whip in hand Jodi frees herself with the dagger, as with a knife.

## Settings

AltUI → Mods → Whip Dagger:

![The Whip Dagger page in AltUI](screenshots/06-altui-page.jpg)

- **Get whip** puts one in the backpack.
- **Damage**, the **tip zone** (from / to) and the **stagger time**.
- **Wrap big enemies**, **Wrap followers**, **Wrap NPCs**: who can be wrapped. Followers and NPCs that can be wrapped also take
  the lash.
- **Execute followers**, **Execute NPCs**: whether the finisher works on them too (only with the matching Wrap switch on, greyed
  out otherwise).
- **Reset to default**.

## Requirements

AltUI 3.1.0 or later (tested with 3.6.0). The settings page needs the Blueprint Loader.

## Installation

Copy `WhipDagger.pak` into `TheKillingAntidote/Mods/`.

## License

MIT, see `LICENSE`. Model, rope simulation, animations and sounds are our own work; no game assets are included.
