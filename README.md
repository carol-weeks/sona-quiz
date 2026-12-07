# Sona Quiz

An accessible music quiz for all ages, for blind and sighted players, on Linux (GTK3, NixOS) and Android.
Guess songs from the 1960s to now in 13 kinds of music: kids and family, pop, rock, country, R&B and soul, hip hop, disco and dance, gospel and Christian, Latin, jazz and blues, reggae, folk, and movies and musicals.

- Five games: Mix it up, Name the song, Who sings it, What decade, and Quiet trivia (no music or internet needed)
- For every age group: everyone, little kids, big kids, teens, grown-ups and seniors. Grown-up songs only play in the Grown-ups group, and songs marked explicit are left out
- 2 to 6 answers to choose from, hints, streaks and best scores, with no time limits
- Every button, link, list and tab is labelled for Orca and TalkBack
- Full keyboard play, high contrast, large text, sound effects, and a built-in voice

## Linux

Build and run: `nix-build && ./result/bin/sona-quiz`

Keys during a quiz: 1 to 6 answer, P play or stop the clip, R read again, H hint, S score, K skip, N next, plus and minus for volume, Escape to end. Press F1 for help.

## Android

Install `SonaQuiz.apk` from the Releases page. To build it: `cd mobile/android && nix-shell sdk.nix --run ./build.sh`.
Keep `mobile/android/release.keystore` and its password file safe. They are not in git, and updates must be signed with the same key.

## The music

No music is included. The game plays short previews that Apple offers, with a link to each song on Apple Music. Playing a clip connects to Apple; nothing about the player is added to the request.
`tools/fetch_previews.py` makes `songs.json` from the list in `tools/songs.txt`.

## License

Sona Quiz is free software under the GNU General Public License, version 3 or later (GPL-3.0-or-later). See `LICENSE`. The songs belong to their owners.
