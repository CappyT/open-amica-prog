# Open Amica Prog beta

This App runs the pre-releases of [Open Amica Prog](https://github.com/CappyT/open-amica-prog). It is
the same App as the stable one, with its own data folder: the snapshots of one App are not visible
to the other. Move a snapshot by hand if you need it in both.

Use the beta App to test a release before it becomes stable. Do not run it on a panel you cannot
reach and reset by hand.

Run one of the two Apps at a time. The panel accepts one session at a time, and two Apps on the same
panel get "busy" from each other. Turn on Start on boot for one of them only.

Installation, options, what the App does and does not do, and the safety rules are the same as in
the documentation of the stable App.

## Options

| Option | Default | Meaning |
|---|---|---|
| `host` | empty | The IP address or host name of the panel. |
| `port` | 5000 | The TCP port of the AmicaWEB PLUS module. |
| `technician_code` | empty | The technician code of the panel. |
| `remote_code` | empty | The remote access code, when the connection asks for it. |
| `verify_after_write` | off | After a write, read the written sections again and compare them. |

## Data and backup

The snapshots live in the `/data` folder of this App. A snapshot holds the codes and the telephone
numbers of the installation. Home Assistant includes `/data` in its backups: protect the backups
with encryption.
