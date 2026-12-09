# Product

<!-- impeccable:product-schema 1 -->

This record comes from the project brief and from the vendor programmer screens. No interview took
place. A line marked `(assumption)` is an inference that the owner must confirm.

## Platform

web

## Stack

Python backend, served as a Home Assistant App behind ingress. The frontend framework is undecided:
the owner decides it. The static comps in `design/comps/` are plain HTML and CSS and bind no
framework.

## Users

One person: the owner of the installation, a technical user who programs the alarm panel of a
home. The owner works at installer level. He knows the panel terms (zone, area, termination,
entry delay) and he reads a diff every day.

He uses the app a few times a year, not daily. Two scenes:

- At a desk, on a laptop, with time: a full backup, a review of the programming, a planned change.
- In the house, next to the panel, on a phone: a zone test after a sensor change, a small fix.

The people who use the alarm every day never open this app.

## Product Purpose

open-amica-prog backs up and programs a Combivox Amica 64 GSM alarm panel over the LAN. It talks to
the AmicaWEB PLUS module on TCP port 5000. It replaces the vendor Windows tool CombiTEC
(Programmatore Centrali) for this panel.

Success: the owner has a current, readable backup of the whole programming. He can change one
parameter and know that the panel holds that change and no other change.

## Positioning

The vendor tool edits the panel memory in place and shows no difference between the file and the
panel. open-amica-prog treats the programming as versioned data: each read is a snapshot, each write
is a reviewed difference between two snapshots, and each write is read back.

## Operating Context

- The page runs in the Home Assistant ingress iframe, inside the Home Assistant sidebar and header.
  Home Assistant provides the login. The page needs no login of its own.
- Viewports: phone width to desktop. Light and dark themes.
- The panel accepts one session at a time. A second client gets "busy". The app opens a session only
  for the time of an operation, then closes it.
- Other clients can compete for the session: another Home Assistant integration, the vendor app,
  the vendor cloud.
- Daily arming and disarming are out of scope. This app is not a keypad.
- Connection parameters: IP address, port, technician code, remote access code.

## Capabilities and Constraints

Operations, as in the vendor tool:

- Read the whole programming, or selected sections.
- Write the programming, whole or selected sections.
- Verify: compare the panel with a snapshot.
- Read the event archive.
- Live test panel: state of zones, areas and outputs; arm and disarm; exclude and include zones;
  switch outputs; switch sirens; bus module and power state.
- Synchronise the panel clock.

Programming sections (Italian label of the vendor tool, then the English label):

| # | Italian | English |
|---|---|---|
| 1 | Zone | Zones |
| 2 | Allarmi speciali | Special alarms |
| 3 | Comunicatore telefonico | Communicator |
| 4 | Messaggi SMS | SMS messages |
| 5 | Trasmissione digitale | Digital transmission |
| 6 | Funzioni generali | General functions |
| 7 | Codici | Codes |
| 8 | Uscite | Outputs |
| 9 | Moduli su bus | Bus modules |
| 10 | Programmatore orario | Time programs |
| 11 | Scenari | Scenarios |
| 12 | Ambienti | Rooms |

Limits from the vendor constants (not measured on a panel): 64 software zones, 8 areas, 76 outputs,
10 scenarios, 8 rooms, 8 time programs, 48 keys, 7 keypads, 4 sirens, 16-character labels.

Phases:

- v1: backup, restore, and a read-only browser of all 12 sections.
- v2: editing of parameters.

Safety constraints. Never weaken them:

- Writing is locked by default. The owner unlocks it with an explicit action.
- The app makes a backup of the panel before every write.
- The app shows the difference of every changed parameter before a write.
- The app can read the written sections back after a write and compare them. The owner turns this
  on in the App options; it is off by default.
- The session state, the busy state and every error are always visible.
- A wrong write can disable a zone or a siren with no visible sign. The interface must treat a write
  as a dangerous operation, not as a form save.

Terminology: the interface keeps the vendor terms, because the manuals and the installers use them.
The Italian term is the reference. The English text is a translation.

Undecided:

- Frontend framework.
- Where the snapshots live and how long they are kept.
- How the write lock is set: a Home Assistant App option, a control in the page, or both.
- Whether the live test panel is in v1.

## Brand Commitments

- Name: open-amica-prog.
- Languages: Italian first, then English.
- Not affiliated with Combivox. The interface never uses the Combivox name as branding, its logo or
  its visual assets. `(assumption)`
- No vendor code, string table or asset goes into this repository.

## Evidence on Hand

- Vendor screens and parameter semantics: the vendor manual and the vendor PC tool. They give the
  fields, the grouping, the value ranges and the Italian labels.
- No logo, no brand asset and no screenshot of this product exist.
- No real programming of the panel is in this repository. The comps use synthetic data, labelled as
  synthetic. Do not present it as a real installation.

## Product Principles

1. Read before write. The app knows the panel state before it offers a change.
2. A write is a reviewed difference. The owner sees each parameter that changes, with the old value
   and the new value, before the panel receives it.
3. Each write has a way back. A backup exists before the write, and a restore is a write of that
   backup.
4. The session is short and visible. The app holds the panel only while an operation runs, and it
   says so.
5. Same sections and same terms as the vendor tool. A person who knows CombiTEC finds each parameter
   without a manual.

## Accessibility & Inclusion

- Colour is never the only signal. Each state has a word or an icon.
- Touch targets of at least 44 px. Full keyboard use on desktop.
- Body text contrast of at least 4.5:1 in both themes.
- Italian and English. Labels must survive the longer of the two texts.
