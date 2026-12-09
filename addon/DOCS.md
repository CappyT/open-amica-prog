# Open Amica Prog

Open Amica Prog backs up and programs an Amica 64 alarm panel over the LAN. It talks to the
AmicaWEB PLUS module of the panel on TCP port 5000. Home Assistant calls an add-on an "app" in
recent releases.

The App is not affiliated with the maker of the panel. It is experimental: read the project
[README](https://github.com/CappyT/open-amica-prog#readme) before you use it on a panel that guards
a home.

## Requirements

- An Amica 64 panel with an AmicaWEB PLUS module, reachable from Home Assistant on the LAN.
- The technician code of the panel.
- No other client on the panel session while the App works. The panel accepts one session at a
  time. The App opens a session for the time of one operation and closes it after.

## Installation

1. Open the App store, then the menu, then Repositories. Enter
   `https://github.com/CappyT/open-amica-prog`.
2. Install Open Amica Prog and open its Configuration tab.
3. Enter the address of the panel and the codes. Save.
4. Start the App. Select "Show in sidebar" to get the panel entry.
5. Open the entry. The page runs inside Home Assistant ingress: Home Assistant does the login.

## Options

| Option | Default | Meaning |
|---|---|---|
| `host` | empty | The IP address or host name of the panel. |
| `port` | 5000 | The TCP port of the AmicaWEB PLUS module. |
| `technician_code` | empty | The technician code of the panel. |
| `remote_code` | empty | The remote access code, when the connection asks for it. |

The codes are password fields. The page shows the connection parameters read-only, with the codes
masked, and offers a connection test. A change of an option needs an App restart.

## What the App does

- Reads the whole programming of the panel and keeps each read as a snapshot.
- Shows a snapshot in plain words, with the term of the panel manual next to each parameter.
- Shows the difference between two snapshots, or between a snapshot and the panel.
- Writes a reviewed change to the panel and reads it back to prove that the panel holds that change
  and no other.

## What the App does not do

- It is not a keypad. It does not arm or disarm the alarm. Use another integration for that.
- It does not use the vendor cloud and it does not send data out of your LAN.
- It does not replace the vendor tool for functions it does not list in its pages.

## Safety

Writing is locked by default. The page shows the lock state on every screen. A write needs these
steps, in this order:

1. Review the difference between the snapshot and the panel.
2. Unlock writing. It locks again after a time and after each write.
3. The App reads the panel and saves an automatic snapshot.
4. The App writes the changed sections, then reads them back and compares.

A wrong write to an alarm panel is worse than a slow write. Keep the technician code, stay near the
panel for the first writes and check the result on the panel itself.

## Data and backup

The snapshots live in the `/data` folder of the App. A snapshot holds the codes and the telephone
numbers of the installation. Home Assistant includes `/data` in its backups, so protect the backups
with encryption. Do not share a snapshot or a backup in an issue or a forum post.

## Support

Open an issue on [GitHub](https://github.com/CappyT/open-amica-prog/issues). Remove the codes and the
telephone numbers from any log or snapshot that you attach.
