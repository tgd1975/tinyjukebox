# Open points and roadmap

What is not verified yet, what is envisioned, and which gaps are known. Everything not listed here is implemented;
the box runs the version of its slot and works with the library on the NAS ([library.md](library.md)).

## 1. Not yet verified on the box

Items of the acceptance checklist ([deployment.md](deployment.md), section 8) that have not been run on the current
box. Rows marked (0.45) check what 0.45 changed:

| Item | Expected |
| --- | --- |
| Cut the power while an album plays | the box starts again and continues at the saved position |
| Reboot without WLAN | the box plays, and not later than with WLAN |
| `kill -9` of the service | restart after about 2 s |
| Failed start (port 443 occupied) | restarts with growing intervals up to 30 s |
| 10 minutes without a tag | the LED blinks green |
| Volume after start and at the maximum (50 % / 82 %) | as loud as intended; otherwise adjust the limits on the web page |

Library, synchronization and self-update ([library.md](library.md)) run on the real devices: the package on the NAS,
filled from the PC, and the box, set up with slots by the playbook. Besides that they are tested on the PC: with a
library and boxes in one process, in a browser, and with the real slot archive for aarch64 on a stand-in for a box
with systemd ([library.md](library.md), section 10). Not seen on the real box yet:

| Item | Expected |
| --- | --- |
| A version that fails | the version before runs again within seconds |
| The playbook on our box, which was set up without a fallback version | the table of the slots shows "Emergency" with the version the box runs ([library.md](library.md), section 6.10) |
| An album that is not on the box | its tag makes the LED flow green, aqua, blue; the album plays as soon as the first track arrived |
| A box without a library and the releases on GitHub ([library.md](library.md), section 6.16): our box unlinked on its page | the section "Version" names the releases; a release shows up there with its day and is installed after it, or with "Install now"; in the mode "ask" the banner is on every tab until it is answered with "Install" or "Skip"; linked again, the box asks the library only |
| A new box set up by the playbook without a library and without an archive | the installer fetches its first version, and the box starts it |
| `./update_library.sh <nas>` and `./release.sh <nas>`, tried with stand-ins for DSM and GitHub only | DSM takes the upload and upgrades the package; the page of the library answers with the new version |
| The package installed anew over the old `var/data`, with another bootstrap password in the dialog, after 0.45 ran once (0.45) | `var/library.log` says that the config names another bootstrap password; a new box joins with the new one, the old one is refused |

The installer, the Docker image and PyPI ([deployment.md](deployment.md), section 5; [library.md](library.md),
sections 3.9 and 8) are tested on the PC: the installer on a folder that stands for a fresh Raspberry Pi OS and on the
stand-in for a box with systemd (packages, sudoers rules, the first start, a second run, defective versions), the
library that hands it out with a library in one process, library and box with one folder, the image as library and
box (also in the workflow). `./update_box.sh` ran through the installer on our box.

The phone as reader of the library ([library.md](library.md), section 5.1) is tested on the PC: the request with a
library in one process, the page in a browser with a stand-in for the reader of a phone. With a phone, a tag
was read on the page of the library on the NAS (Pixel 9a, Chrome, the self-signed certificate accepted by hand).
Which of the two makers the tag was from, and whether a tag that the box knows is shown with its name, was
not noted; the page answers both itself:

| Item | Expected | If not |
| --- | --- | --- |
| The page of the library, its self-signed certificate accepted by hand | the tab "Tag management" has the button "Scan tag" in the card "Create a new tag", and the scan starts after Chrome asked for NFC (seen with a Pixel 9a, and with Chrome 113 in an Android emulator) | the tap on the button says why |
| A tag of each maker at the phone (UID begins with `04`, with `1D`) | the page shows the tag with its UID, not "Diesen Tag kann das Telefon nicht lesen" | there is no way for these tags: the browser gives no UID for them |
| A tag that the box knows | is shown with its name and album and not as "new": the UID from the phone is the UID the box stored | the page has to convert the UID; the rule is then known. The tag that was added by mistake is removed in "Tag management" |

The app for phones ([app.md](app.md)) is tested on the PC – the library side with a stand-in, the sync module against a
real library, the page with a phone paired in the browser – and tried in the Android emulator: pairing, a tile that
loads and plays an album, positions and journal in the library, the login of expert mode, the settings, the logout back
to simple mode. The emulator has no NFC and no camera. On a real phone (Pixel 9a, 0.47.0): installed from "Add a phone",
paired with the QR code, in the tab "Boxes" as a phone, a tag read. The album flickered and stuttered while the tag lay
there (its journal: "tag" and "end" ten times a second), and the buttons at the top lay under the status bar – both
changed in 0.48.1. Not seen on a real phone yet:

| Item | Expected |
| --- | --- |
| The probe (`app/probe/`) with tags of both makers, with and without a case | its log answers section 10 of app.md: how fast and how reliably a tag is found, how late a removal is reported; the result decides presence or touch |
| A tag on the back of the phone (0.48.1) | its album plays from the saved position; the band is blue; it does not flicker or start again while the tag lies there |
| The tag taken away, put on again; lifted for a moment | ends and continues at the position; a lift under 1 s changes nothing |
| Screen off while it plays, then on with the tag still there / taken away | plays on; on the screen again: nothing changes / the playback ends within 2 s |
| An unknown tag | yellow band and the sentence; the tag is on the page of the library, not linked |
| Headset buttons, lock screen, headphones pulled | play/pause, next, previous; the playback pauses |
| The volume limits set on the page | the phone never plays louder than the share set for speaker or headphones |
| Without the library (away from home) | the albums in the cache play; positions and journal arrive later |
| Expert mode: "Scan tag", an upload of an album, a backup saved, a link to Spotify | the UID appears on the page; the files are chosen; the backup is in "Downloads"; the link opens in the browser |
| A release with a new version | the phone installs it over the older one, signed with `APP_SIGNING_KEY` |
| Spotify: the registration with an account of the family subscription, the client ID in the tab "Spotify", a tag of Spotify on a phone with the Spotify app | plays in the Spotify app from the saved track and second, stops when the tag is taken away, the volume stays within the limit, the statistics count it; without the Spotify app: "This tag plays on a box" |
| The storage of the phone full while it plays; a half line appended to `files/sync/journal` (debug build, `run-as`) (0.45) | no crash, logcat says "cannot be stored"; after a restart the library receives `recovery_gap` |
| A station with a .pls or .m3u, and one whose playlist cannot be reached (0.45) | it plays; the unreachable one leaves the screen responsive and ends as broken after 10–15 s |

Verified on the box: RFID reading of the existing tags, tag on/off/change, a whole album without dropouts, recovery
after `pkill rfid-reader` and after a reset of the RC522; pairing, playback on the headset, silent speaker, headset
buttons, volume limit, pause on loss of the headset and resume, reconnect after a reboot. With 0.45: the headset
switched off while an album plays (pause, no sound from the speaker) and a headset that was louder before (the start
value of the box counts); `rfid-reader` built on the box without warnings, tags left on it, swapped and stacked, the
RC522 reset with a tag on it, a stopped reader replaced after about 30 s, no reader left after the service stops. With
the library: the package on the NAS with its page, the first filling, the handshake of the box, its changes and its
journal delivered; the first slot installed by the playbook, started by `tinyjukebox-start` under systemd and confirmed
by the health check after an album played because of a tag – with `rfid-reader` and the sound of the slot; two later
releases that the box installed by itself.

Verified on a phone with 0.45: installed from "Add a phone"; the app swiped away while an album plays, loads and is
paused; tag B put on while the app was in the background; another controller; a download interrupted by airplane
mode and by killing the app.

The web page and the user documents in two languages are tested on the PC: the text files and the documents by
tests, both pages in a browser in German and in English (`scripts/pages/check.sh`). Not seen yet:

| Item | Expected |
| --- | --- |
| The English page on a phone | no text that is cut off or does not fit its button |
| The package of the library in a DSM that is set to English, and in one set to German | name, description and the dialog of the installation in that language (`displayname_ger`, `description_ger`, `install_uifile_ger`) |
| The English manual, read against the English page | every label it quotes is on the page |

The folder of the covers and the logout of a page that is left alone (0.29) are tested on the PC, the upgrade of the
package with its scripts in a stand-in for DSM. Not seen yet:

| Item | Expected | If not |
| --- | --- | --- |
| The upgrade of the package on the NAS from 0.28 | `var/library.yaml` has `images-folder` instead of `cards-folder`, with the same folder; the library starts and the stations have their covers | the library does not start and `var/server.log` names the key: rename it by hand in `var/library.yaml` |
| The first start of 0.29 on the box | the covers of the stations are in `json/images/`, the tab "Radio" shows them | they come again from the library |
| A page left open for more than 30 minutes, on the PC and on a phone | the login page with "You were logged out: nothing was done on this page for 30 min." | – |

Spotify ([architecture.md](architecture.md), section 4.1) is built and tested on the PC with a stand-in for Soloist,
and has played on the box since 0.48.2: "Connect" with the Spotify app of a phone (the app reports a failure
afterwards, because `soloist --pair` ends once it has the login), the login kept by the next Soloist, "Test" of a
playlist with "next" and "back". The rest of the trial needs the Spotify account of the box and a phone logged in to
it. Reports of Soloist: <https://github.com/spotify/soloist/issues>.

| Assumed while building | If the trial shows otherwise |
| --- | --- |
| PipeWire with WirePlumber, started by the box with a setup of its own: one output into a named pipe, no sound card, no Bluetooth | PulseAudio (`module-pipe-sink`), or the stand-in for libpulse of report no. 2 |
| The box reads the pipe and hands the sound to `aplay`; no sound for 15 s while playing restarts the track | – |
| Soloist is started per playback and ended afterwards (with the speaker on: while no tag is on the box) | kept running after the first use |
| Commands with `soloist ctl`, events from `soloist ctl trace` | a WebSocket client, if the calls are too slow for the skipping |
| Every kind of link is accepted: album, playlist, track, episode, podcast, audiobook, artist | the page refuses the kinds that do not start |
| A WLAN lost while it plays: Soloist keeps reporting the login | the box counts the login as gone after 10 s and has to be connected again |
| Soloist plays a single track (`play spotify:track:…`) and tells the position with `now --json` – the doors of the advent calendars rely on it ([architecture.md](architecture.md), section 4.2) | the position of the box alone, or the start of the album with skipping |
| A track appended to a playlist since it was played to its end shows up in the queue of the next Soloist (`queue 1 --json`, `source` not `autoplay`) – the growing advent calendars rely on it ([architecture.md](architecture.md), section 4.2) | the box cannot tell a new chapter: then it starts the playlist after the saved chapter and lets Spotify play on |

| Try | Expected |
| --- | --- |
| Key entered | "Player" shows "Ready" with the day of the build and its last day |
| "Connected since …", then the box restarted and its power cut | the login is still there |
| A playlist, an album, an audiobook, a podcast on a tag | plays in order, LED aqua then blue, on the speaker and on the headset |
| Take the tag off in the middle of track 20, put it on again | continues at track 20 at the position, silent while it skips; how long it takes |
| A playlist that was changed meanwhile | finds the track at its new place, or starts from the beginning if it is gone |
| The last track ends | finished (LED blue, blinking); what Spotify would add is not played |
| Pause, next, back, back held; headset off and on | as with an album |
| On the phone with the account of the box: pause, skip, shuffle, volume while a tag plays | undone by the box; music started on the phone pauses the box until "play" |
| Without WLAN, WLAN lost while it plays | LED aqua, plays on when the WLAN is back |
| Speaker switched on, no tag: play from the phone | the box plays; its buttons steer it; a tag ends it; 10 minutes paused: LED green |
| Another account in the WLAN: is the box offered to it, can it take the login? | not offered while avahi holds the port – then "Connect" is the only way in |
| Memory and processor of the Pi 3 while it plays and while Soloist only waits; size of the cache | nothing has to be limited |
| A new build of Soloist from Spotify while the login stays | plays on with the new build |
| The phone plays on the box, Soloist stopped for 15 s (`kill -STOP`) (0.45) | the buttons of the box and a tag react at once |
| The headset switched off while the phone plays on the box (0.45) | silent at once, nothing on the speaker, the phone shows paused |
| The phone plays on the box, a tag placed that the box has never seen (0.45) | the phone shows paused, the LED is yellow, `pgrep -af soloist` finds nothing |
| "Connect" while a tag plays and while the speaker waits (0.45) | `pgrep -af soloist` shows only `--pair`; afterwards the tag plays on from its position, and the app offers the speaker again |
| A tag of Spotify, the WLAN off for an hour (0.45) | LED aqua all the time; it plays from the position when the WLAN is back |
| Soloist ended (`pkill -f "soloist -n"`) while paused, and while playing (0.45) | it stays paused and "play" goes on; playing, it plays again at the position |
| The `aplay` of Spotify stopped (`kill -STOP`), then the tag taken away or the headset switched (0.45) | the box reacts within 2–4 s |
| Autoplay of the account of the box on, and off: "Test" of an entry of one track (the title song, 42 s) (0.50) | finished at its end, nothing else is heard |
| Advent calendar "Diebstahl im Weihnachtsdorf", the figure of day 3 (two parts) with "Only from its day" off, autoplay on (0.50) | part 2 follows part 1; how long the gap is; at the end finished, nothing else is heard; taken off in part 2 and placed again: continues there |
| The figures of day 1 and day 24 (0.50) | summary, title song and door 1; door 24, final song and outro; both start at once |
| Advent calendar "Growing" with a playlist of your own: three tracks played to their end, a fourth added in the Spotify app, a figure placed again (0.49) | the fourth plays, not the first three; without a fourth track the third plays again from its beginning |
| A figure of a later day; the box without WLAN after a power cut with the figure of yesterday (0.49) | LED yellow, blinking, nothing plays; yesterday's day stays open and plays once the WLAN is back |
| The same figures on a phone with the Spotify app (0.50) | as on the box, by the date of the phone |
| The key entered: the real archive of Soloist (0.45) | it fits the limits of the unpacking; otherwise the log says "cannot unpack the new build" and `MAX_REST` has to go up |

## 2. Open measurements and observations

| Topic | State |
| --- | --- |
| Start time | not measured on trixie. The previous system was ready about 15 s after power-on. Measure with `systemd-analyze` and `systemd-analyze blame` |
| Sound start and stutter | `albumplayer/buffer-time: 2000` is in use since 2026-10-19 (radio paused with 200 ms on WLAN with power saving); latency values ([operations.md](operations.md), section 8) and stutter under load (tag change, upload) have not been recorded. Radio, measured 2026-11-08 on one direct station (`radio.startup`, [library.md](library.md), section 4.22): first audio after 0.9–1.3 s on speaker and headset, no break of the sound; the station sends more than the 2 s of the buffer at once, so the buffer costs no time there. Paging a switched-off headset every 15 s cost the WLAN 7–17 % of its packets and the start 4–9 s – since 0.48.0 the box pages it only for a minute ([drivers.md](drivers.md)); verified with 0.48.1 and the headset switched off: no lost ping, every connection answers, first audio after 0.9–1.0 s. Still to measure: M3U/PLS and HLS stations; then agree a target for the start and the breaks and choose a fix if one is needed (playlist, connection and probing of ffmpeg, buffer, decoder or output). A smaller buffer starts sooner but bridges shorter gaps. No promise of zero delay or no breaks for every station |
| WLAN while playing over Bluetooth | WLAN and Bluetooth share one radio chip on the Pi 3. Radio over the headset (2026-11-08): no lost ping to the router, answers after at most 150 ms, every connection to the station answers; the effect on uploads has not been measured |
| Power supply | the kernel of the previous system reported under-voltage on its last start; power bank and cable have not been checked. A reset of the RC522 (2026-10-04) may have the same cause – not proven |

## 3. Known gaps

No plan exists for these yet.

| Gap | Consequence |
| --- | --- |
| The backups that a box without a library makes by a schedule lie on its own SD card, unless another folder is set (`backups-folder`, or on its page) | against a broken card only a backup helps that was fetched from it, or one in a folder on another drive; the schedules are off until they are switched on ([operations.md](operations.md), section 10.2). With a library everything a box needs to be rebuilt is there, and the library makes backups by a schedule |
| A backup is put back by hand | stop, unpack, start ([operations.md](operations.md), section 10.3); tried on the PC, not on the NAS and not on a box |
| The slot scripts in `deploy/slot/` have few automated tests: the test bed that proved them is not kept | power cuts while unpacking and switching, trigger files, the fallback slot and `--root` are untested since; `tests/sync/test_slots.py` covers a link to nothing (R7), a slot changed by hand (U10) and notes that a power cut left empty. Before a change of the scripts that goes beyond a correction, build the test bed again ([library.md](library.md), section 9.8) – the changes of 0.45 (notes written atomically, R7, refusals per key) were made without it |
| uv in the build of the slot is pinned with its checksum (`UV_VERSION`, `UV_SHA256` in `scripts/build_slot_aarch64.sh`) | dependabot does not see it: raise it by hand from time to time, with the checksum that the release of uv publishes |
| The build of the slot sets `UV_LEGACY_TAR_BACKEND=1` for uv (`scripts/build_slot_aarch64.sh`), because the emulator of Docker Desktop on the PC is older than QEMU 10.0.8 and gets a system call wrong that uv uses since 0.13.0 ([library.md](library.md), section 6.15) | the switch is uv's own, meant for a transition: uv will drop it one day, and a variable it does not know is ignored without a word. **To be checked from time to time, and whenever the build on the PC fails with `failed to inspect … Invalid argument (os error 22)`:** which emulator Docker Desktop has – `docker run --rm --platform linux/arm64 -e QEMU_VERSION=1 debian:trixie /bin/true` prints it. From QEMU 10.0.8 on the error is corrected: take the line with the switch and its comment out of the script, build the slot once on the PC, and remove this entry and the paragraph in library.md. If uv drops the switch before Docker Desktop has such an emulator, the build on the PC needs another way: a newer Docker Desktop, or the emulator of the workflow (`docker run --privileged --rm tonistiigi/binfmt --install arm64`, to be repeated after every start of Docker Desktop). The workflow on GitHub is not concerned in either case |
| The process of the library on the NAS is not restarted after a crash | the package is started again by hand in the Package Center; a systemd unit in the package would do it ([library.md](library.md), section 3.6) |
| `json/backup/` of a box without slots is never cleaned up | one folder per start with changed data. A box with slots does not write it; what is there from before stays |
| Hardware, real BlueZ/BlueALSA and the Ansible roles have no automated tests | covered only by the acceptance checklist |
| `deploy/scripts/install_service.sh` installs the unit of a box without slots to `/lib/systemd/system`, the playbook to `/etc/systemd/system` | use the playbook; the script is a leftover of the manual installation |
| The role of a web user can only be changed with `tinyjukebox-users` on the box | – |

## 4. Envisioned

Not scheduled, in no particular order.

| Idea | Precondition / note |
| --- | --- |
| Read-only root file system (overlayfs) | needs a separate data partition for `/srv/tinyjukebox`; the system partition would then not be written during operation |
| Samba share for the albums, as an Ansible role of its own | only if upload through the web page and `rsync` prove insufficient |
| Shorter start time | measure first (section 2); candidates beyond the services already disabled: swap small or off |
| The box on a computer with a USB RFID reader and the keys of the computer, and a page for guests that shows without a login what plays | a concept, nothing implemented: [concept/desktop-box-concept.md](concept/desktop-box-concept.md) |
