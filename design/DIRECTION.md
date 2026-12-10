# Design direction

This document proposes the interface of open-amica-prog. The section "Decisions" holds the choices
of the owner. The selected direction becomes `DESIGN.md` after the first build.
[PRODUCT.md](../PRODUCT.md) holds the product facts. The current reference comp is
[comps/option-c-guided.html](comps/option-c-guided.html), described in "UX pass for a newcomer".

## How to look at the options

Open each file in a browser. Each file holds the same four screens with the same synthetic data, so
the options compare like for like.

| Option | File | Preview |
|---|---|---|
| A, Permesso di scrittura | [comps/option-a-permesso.html](comps/option-a-permesso.html) | [preview](comps/preview/option-a-permesso.webp) |
| B, Scheda impianto | [comps/option-b-scheda.html](comps/option-b-scheda.html) | [preview](comps/preview/option-b-scheda.webp) |
| C, Piano di modifica | [comps/option-c-piano.html](comps/option-c-piano.html) | [preview](comps/preview/option-c-piano.webp) |

- The screens are: overview and connection, backup and restore, zone list and zone detail, write
  confirmation with the difference.
- The write lock control works. Use it to see the unlocked state on each screen.
- The link "Inverti il tema" at the bottom of each page changes between light and dark.
- Below 900 px each comp changes to the phone layout. On a phone, tap a zone to open its detail.
- The comps are plain HTML and CSS, with no script. They are not application code.
- The data is synthetic. It does not describe a real installation.
- The comps show the v2 state (a parameter in edit, pending changes). In v1 the same screens show
  values without edit controls, and the write screen appears only for a restore.

## Use scene

The owner opens the page a few times a year, inside Home Assistant. At a desk he uses a laptop in
daylight. In the house he stands next to the panel with a phone. Both themes are necessary: the page
follows the theme of Home Assistant.

The work is slow and careful. A wrong write is worse than a slow write. The interface must make the
panel state readable first, and make a write a deliberate act.

## Interaction model, common to all options

### Information architecture

- **State**: connection parameters, session state, alignment between the panel and the last backup,
  clock difference.
- **Programming**: the 12 sections of the vendor tool, with the vendor names and the vendor order.
  Each section is a list of elements (zones, codes, outputs) and a detail of one element.
- **Backups**: each complete read is a snapshot. A snapshot has a date, a short identifier, a type
  (manual, or automatic before a write), a note, and its difference from the panel.
- **Pending changes**: the set of parameters that differ from the panel and are not written.
- **Event archive** and **test panel**: separate views. The comps do not draw them.

### Write procedure

A write follows one procedure. A restore follows the same procedure, because a restore is a write of
an old snapshot.

1. The owner changes parameters. The page keeps the changes locally. No session opens.
2. The page shows the difference: section, element, parameter, value on the panel, value to write.
3. The page adds a warning to a dangerous change. Example: a zone that stops the activation of the
   sirens.
4. The owner confirms that he read the difference.
5. The app reads the whole panel in one session, saves an automatic backup and checks that the
   panel still holds the reviewed state. Then it closes the session.
6. In a second session the app writes the changed sections, then sends the end of programming,
   and closes the session: the same sequence as the vendor tool.
7. When the App option "verify after write" is on, a third session reads the written sections
   again and compares them with the expected values. The option is off by default.
8. If the comparison finds a difference, the page shows it and offers the restore of the automatic
    backup.

Each condition shows its evidence next to it: the backup identifier, the time, the number of
sections. A statement without evidence is not sufficient for a write.

### Session and error states

Each state has a word and an icon. Colour is never the only signal.

| State | Italian label | The page |
|---|---|---|
| No session | Sessione chiusa | Works on the last snapshot. This is the usual state. |
| Operation in progress | Sessione aperta | Shows the ordered steps of the operation and a cancel control. Refuses a second operation. |
| Panel busy | Centrale occupata | Says that a different client holds the session. Shows the next attempt and a cancel control. |
| Code refused | Codice rifiutato | Stops. Does not try again automatically. |
| Panel not reachable | Centrale non raggiungibile | Shows the address and the error. Offers a connection test. |
| Write interrupted | Scrittura interrotta | Stays on screen until the owner acts. Offers a verify, then the restore of the automatic backup. |
| Written, not verified | Scritta, non verificata | Every section and the end of programming went through, but the read-back failed. Offers a verify first, then the restore of the automatic backup. |
| Read-back different | Rilettura diversa | Lists the parameters that differ. Offers the restore of the automatic backup. |

An operation always shows its steps in the same order: connection, backup or read, write, read-back,
close.

### Layout rules

- One layout from 360 px to desktop. A list and its detail are side by side on a wide screen and are
  two pages on a phone.
- Under Home Assistant ingress the page sits next to the Home Assistant sidebar. The usual width on a
  laptop is approximately 1100 px to 1200 px, so each option must work at that width.
- Touch targets are 44 px or more on a phone.
- A field shows its limit: a description shows "9 di 16".
- Italian is the reference text. English is a translation. The vendor terms stay as they are.

## Option A: Permesso di scrittura

**Idea.** A write needs a permit. The interface takes its language from lockout tags and safety
signs: a small set of signal colours, each with one meaning.

- **Type**: Overpass, a typeface drawn from road sign lettering, with Overpass Mono for values and
  identifiers.
- **Colour**: a dark blue navigation rail. Green means locked or verified. Signal yellow means
  writing is unlocked. Red means danger. Violet marks a pending change and nothing else.
- **Density**: medium. Rows of 40 px to 44 px.
- **Signature**: while writing is unlocked, a yellow and black band stays at the top of each screen
  with the time to the automatic lock. The write screen is a permit with four numbered conditions.
  The write control comes after the last condition.
- **Organisation**: a side rail with the operations and the 12 sections. On a phone, a bottom bar
  with four items. The overview starts with four state lines: writing, session, alignment, changes.
- **Difference view**: one row for each parameter. The parameter name is in the centre, the panel
  value on the left, the new value on the right.
- **Risk**: the most guarded of the three. The rail uses 250 px of width in the ingress frame.

Disciplines taken from the directions that did not win (see "Directions weighed"):

- Evidence next to each statement.
- One colour reserved for pending changes.
- Field limits shown as a count.
- The difference symmetric around the parameter name.
- A fixed, ordered track for each operation.
- All 64 zones in one list, with their area membership, without pages.

## Option B: Scheda impianto

**Idea.** The programming is the installer sheet that hangs inside the panel door: one dense table
for each section, read line by line.

- **Type**: Archivo Narrow for labels and column heads, Archivo for values.
- **Colour**: a bottle green top bar. Printed labels are black. Values read from the panel are pen
  blue. A pending change has a highlighter yellow ground.
- **Density**: high. Table rows of 32 px to 34 px on desktop.
- **Signature**: the zone and area matrix. Each zone is a row, each of the 8 areas is a column with a
  tick, and the last row counts the zones for each area.
- **Organisation**: a top bar with the views, and below it a strip of section tabs in the vendor
  order. The overview is a cover sheet: panel data on the left, the index of the 12 sections on the
  right with a checkbox for each section and the commands Leggi, Verifica, Scrivi. This is the
  nearest of the three to the vendor tool.
- **Difference view**: a table with the columns section, element, parameter, on the panel, to write.
- **Risk**: dense. On a phone each row becomes a block and the matrix loses its columns. The unlocked
  state is the least visible of the three: an amber chip and one notice line.

## Option C: Piano di modifica

**Idea.** The programming is versioned data. Each state of the panel is a point on a timeline, and a
write is a reviewed set of minus and plus lines.

- **Type**: Atkinson Hyperlegible Next with Atkinson Hyperlegible Mono. Its letters and digits are
  hard to confuse (0 and O, 1 and l), which matters for codes and parameter values.
- **Colour**: a pale violet side column and an indigo action colour. Red and green lines carry the
  old value and the new value, always with a minus or plus sign. Amber marks all that is not yet on
  the panel.
- **Density**: medium.
- **Signature**: the timeline at the side. From the top: the pending changes, the panel now, then
  each backup. A bar with the count of pending changes stays at the bottom of each screen.
- **Organisation**: a top bar with the views and a search field, the timeline on the left, the
  content on the right. On a phone the timeline is its own page. A backup opens as a page with its
  difference from the panel and the command "Ripristina questo stato".
- **Difference view**: blocks grouped by section and element, with a minus line and a plus line for
  each parameter. A write plan with four steps is next to the blocks.
- **Risk**: looks like a code review tool. A person who does not read diffs every day finds it less
  direct than option A. The red of an old value is near the usual colour of an error, so the
  danger warning uses solid amber.

## Directions weighed

The work followed the impeccable skill. A direction came from the world of the user, not from the
tools he operates, so a terminal or an alarm keypad was not a candidate. The seven candidates, by
resonance: installer zone sheet, change notation, wiring diagram and terminal labels, lockout tag and
permit, maintenance register, operation checklist, boxed paper forms. The roll of the skill assigned
the fourth candidate, which is option A. Option B is the first candidate. Option C is the second.

The skill also dealt six directions from its catalogue. None is a full alternative. Each one gave a
discipline to option A:

| Catalogue direction | Result | What option A took |
|---|---|---|
| Monochrome product marketing | Declined: a grey screen with one accent | Evidence next to each statement |
| Orienteering map | Declined: no spatial data | One colour reserved for the change layer |
| Cassette inlay card | Declined: handwriting does not fit a tool | Limits shown as a count |
| Centre rail reference page | Declined as a look, useful as structure | The difference around a centre column |
| Transit diagram | Declined: forces a dark ground | A fixed, ordered track for each operation |
| Black and white data field | Declined: no state colour | All zones in one field, no pages |

One more path is always open: the standard look of Home Assistant, with its cards, its typeface and
its colours. It is not drawn here. Select it if the page must look like a part of Home Assistant.

## What the comps do not show

- The event archive, the test panel and 11 of the 12 sections.
- The states "code refused", "panel not reachable", "write interrupted" and "read-back different".
  The table above describes them.
- The first run, with no connection and no backup.
- English text.

## Checks done

- Each comp was rendered in headless Chrome at 1440 px and 390 px on its four screens, and at 1180 px
  on the zone screen.
- The dark theme and the unlocked state were each rendered on some screens of each comp, not on all
  of them.
- The impeccable detector found no contrast or heading problem in the final files. It reports
  "cramped padding" on tables that sit inside a bordered panel; the cells have their own padding.
  It also notes the striped band of option A, which is the unlocked signal of that option.
- No person tested the comps on a real phone or inside the Home Assistant frame.

## Fonts

The folder `comps/fonts/` holds the Latin subset of six font files for the three options, from Google
Fonts. All are under the SIL Open Font License 1.1. The application keeps only the family of the
selected option and adds the licence file. A local application does not load fonts from a CDN.

## UX pass for a newcomer

The comp [comps/option-c-guided.html](comps/option-c-guided.html) is option C with the zone matrix
of option B, changed for a reader who is technical but is not an alarm installer.
[Preview](comps/preview/option-c-guided.webp). The link "Mostra o nascondi il primo avvio" at the
bottom of the page changes to the first-use state.

Rules of this pass:

- **Plain label first, vendor term second.** Each parameter has a plain name ("Come reagisce") and,
  below it in small text, the term of the manual ("Tipo zona"). A value follows the same rule:
  "Allarme dopo il ritardo", then "Ritardata".
- **Help in place.** A tap on the label opens the explanation below the row. It stays open while the
  value changes, and one explanation is open at a time. It works with touch and with the keyboard.
  There is no hover tooltip. Each explanation has up to four parts: "Cos'è", "In pratica", "Di
  solito", "Se è sbagliato".
- **A select shows its effect.** Below a changed or important control, one line says what the current
  value does ("Con questa modifica il sensore dà allarme anche quando è inserita l'area Notte").
- **Concepts on request.** The button "Guida" opens a panel with the three steps of the work (read,
  change, write) and 11 terms: centrale, zona, area, inserire, zona aperta, scenario, backup, modifica
  non scritta, scrittura, verifica, sessione. There is no tutorial.
- **Common parameters first.** The zone detail shows 5 parameters. The other 14 are behind "Avanzate",
  in four groups.
- **Zone matrix.** Only the areas in use are columns, with their names. The last row counts the zones
  of each area. On a phone each zone shows its areas as named chips and the counts move above the list.
- **Each difference says its effect.** A row of the difference has a line "In pratica". A dangerous
  row has "Che cosa succede" and "Che cosa fare", and each row has a control "Togli". Values carry
  their name or unit ("2 Interno", "5 minuti").
- **First use.** With no backup, each screen says what is missing and points to the first read. The
  state screen shows the three steps one time.
- **Plain words for the operations.** "Collegamento" for the session, "Confronta" for verify, "Scrivi
  sulla centrale" for the write.
- **Width.** Below approximately 1330 px the zone list and the zone detail are two pages, as on a
  phone. The matrix needs the full width.

Source of the help text: the Amica 64 LTE manual, chapters 5.2 (zones), 5.5 (siren) and 5.10 (codes).
A statement that the manual does not make has the mark "(da verificare)" in the page:

- the meaning of "Attiva bip" (the manual has an option "Buzzer", the match is not confirmed);
- what a zone with no area does;
- what the panel reads when the termination does not match the wiring;
- the usual value of "Attiva sirene", "Aree comuni" and "Zona software";
- the effect of a high pulse count.

Limits of this pass:

- Help text exists for the zone parameters, the connection parameters and the rows of the difference.
  The other 11 sections have a one-line description only.
- The comp uses the Popover API for the guide and the `name` attribute of `details` for the help.
  Both need a recent browser. The application can use components in their place.
- Rendered in headless Chrome at 1440 px, 1180 px and 390 px, with the help open, in the first-use
  state and with the guide open. The dark theme was rendered on three screens. The detector reports
  only "cramped padding" on the field rows.

The matrix hides the areas with no zone, while the zone detail shows all 8 areas (decision 17).

## Decisions

The owner decided these points on 2026-12-09.

1. Direction: option C (Piano di modifica) for the whole app. The zone section uses the zone by area
   matrix with totals of option B, because it shows the area coverage at a glance.
2. Write lock: none. The vendor tool has none, and the owner wants no protection beyond the
   vendor tool except the confirmation (3), the automatic backup (4) and the danger warnings (9).
3. Confirmation before a write: a checkbox "Ho rivisto le N differenze e gli avvisi".
4. Automatic backup before a write: the whole programming, so each backup is a complete restore
   point. The read time is measured in v1.
5. Busy panel: 5 automatic attempts, 20 seconds apart, with a countdown and a cancel control. Then
   the app stops and says so.
6. Codes: user, technician and remote codes and telephone numbers are masked in the page, with a
   "Mostra" control. Snapshot files are not encrypted by the app: the Home Assistant backup
   encryption protects /data. A downloaded file carries a warning that it contains codes.
7. Snapshots: in the App /data folder. The app keeps the last 50 automatic snapshots. Manual
   snapshots stay until the owner deletes them.
8. Test panel: after v1. First measure whether a session on port 5000 disturbs other clients of the
   panel, such as a Home Assistant integration that uses the web module.
9. Danger warnings: a zone that stops the activation of the sirens (siren flag off, or zone put in
   test) or leaves all areas, a changed zone type, termination or EOL resistors, a siren that is
   no longer installed or has no area left (bus sirens, radio sirens, siren areas of the general
   functions), a siren time of zero, a removed telephone number, a changed technician, remote or
   master code.
10. English terms for the vendor labels: open, decided during the implementation of each section.
11. Frontend: SvelteKit, static build served by the Python backend, with the freedo patterns
    (ingress path prefix, i18n it/en, headless Chrome checks).
12. Labels: the plain name comes first and the vendor term stays below it in small text, in all
    sections. The owner can match the vendor manual and talk to the installer.
13. Help text: every parameter of the 12 sections has help text in v1 (what it is, in practice,
    usual value, effect of a wrong value). The source is the vendor manual.
14. Items marked "(da verificare)": checked against the vendor manual and the vendor tool. What
    stays open goes to the installer as a list of questions. No test writes on the panel.
15. The help of the codes shows the factory values of the manual (technician 000000, remote 111111),
    so the owner can recognize codes that were never changed.
16. The siren time warning of decision 9 stays.
17. Zone matrix: only the areas in use are columns, so the matrix stays readable on narrow screens.
    An area with no zone gets a note below the table. The zone detail always shows all 8 areas.
18. Connection parameters (IP address, port, technician code, remote code): options of the Home
    Assistant App, with the codes as password fields. The page shows them read-only, codes masked
    with "Mostra", and offers the connection test. A change needs an App restart. This follows the
    configuration model that Home Assistant expects from an App.
19. End of programming: the app sends it after every changed section is written and before the
    read-back, the same sequence as the vendor tool. After an interrupted write it is not sent.
20. Cancel acts only before the first write command. After it the
    plan runs to the end, because a half-written programming is worse than either state.
21. Text in the page: keep the plain label and the vendor term (decision 12), but no descriptive
    sentences under titles, buttons or steps, and no introduction boxes. The help of a parameter
    opens only on request. Full sentences stay only for dangers and errors.
22. A write whose sections and end of programming all went through, but whose read-back failed,
    has its own state: "Scritta, non verificata". The page offers a verify first.
23. A write uses separate sessions, each the same sequence as an operation of the vendor tool: read
    and compare, then write and end of programming, then the optional read-back. Between them
    another client can take the panel; the busy policy of decision 5 applies to each session.
24. The read-back after a write is an App option, off by default. With it off, a successful write
    ends in "Scritta" and the page offers "Confronta" as a manual verify.
25. Navigation in Programmazione: no select menus. The tables of a section with one element form
    one list, and each row opens its detail at once. Each table with many elements gets a tab
    above the list. The tabs stay on one row that scrolls sideways. The section opens on its main
    table; the list of one-element tables is the last tab, "Altre impostazioni". A section with
    one table has no tabs. A row shows the name of its element, not the
    name of the table. When a section or an element is open, the side columns collapse and a path
    ("Sensori > 1 Ingresso") leads back, so the detail gets the full width.
26. Elements and parameters that are not in use, not connected or not active are grey. They stay
    readable and keep their place in the list.
27. Each kind of value has its own sign, in the place of the edit control of the comp: a check box
    and Si or No for a yes or no value, chips for a set, a field well with "9 di 16" for a text,
    monospaced digits with the unit for a number, the plain label for a single choice. Each
    parameter is one row, label left and value right; on a narrow screen a value that needs the
    width goes below its label. The kind decides the place, never the length of the value.
28. Editing (v2) starts after the first write and restore test on the real panel, because an edit
    uses the same write pipeline.
