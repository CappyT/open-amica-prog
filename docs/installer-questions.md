# Questions for the installer

The help text of these parameters is not confirmed by the vendor manual or by the vendor
code. Generated from src/open_amica_prog/helptext/*.toml by
`python -m open_amica_prog.helptext > docs/installer-questions.md`. Do not edit by hand.

## Zone (zones)

- `areas` (Aree di appartenenza): What does a zone with no area do: is it never armed, or does it still alarm as a 24-hour zone?
- `line_termination` (Terminazione): What does the panel report (alarm, tamper, fault) when the programmed termination does not match the sensor wiring?
- `eol_type` (Resistenze di bilanciamento EOL): What does the panel report when the programmed resistor set does not match the resistors fitted in the sensor?
- `eol_custom` (Resistenze di bilanciamento EOL): What does the panel report when the programmed custom resistor differs from the one fitted in the sensor?
- `timed_output_disarmed` (Attiva uscita temporizzata a impianto disinserito): Which outputs does this option start: the ones set as timed activation from zone? How are they tied to this zone?
- `timed_output_armed` (Attiva uscita temporizzata a impianto inserito): Which outputs does this option start: the ones set as timed activation from zone? How are they tied to this zone?

## Gruppi zone AND (zone_and_groups)

- `first_zone` (Prima zona): Does a zone that is in an AND group still alarm alone, or only as part of the pair?

## Aree (areas)

- `quick_arming` (Inserimento rapido): Does quick arming work without a code on every keypad type, and does disarming still need a code?

## Numeri telefonici (phone_numbers)

- `special_sms_events` (Eventi SMS speciali): What is the 14th special SMS event, shown here as 'arm/disarm failed'? The manual lists only 13 events.

## Comunicatore telefonico (communicator_settings)

- `anti_jammer` (Anti jammer su squillo): What do the anti-jammer levels High, Medium and Low change on the panel (ring detection threshold, timeout, number of retries)?
- `country` (Nazione): What does the Country field change on the panel (line tone detection, dial rules, voice language)?

## Trasmissione digitale - report allarmi (report_alarm_events)

- `arm_total` (Ins. totale): In the alarm report, does 'Ins. totale' report the full arm or the full disarm? The manual text describes the disarm of the whole panel.

## Parametri ip di Centrale (ip_transmission)

- `cloud_connection` (Tipo connessione): What do the raw values 4 to 15 of the cloud connection type mean? The vendor program shows only 0 to 3.
- `cloud_disconnect_on_lte_voice` (Disconnessione cloud durante la fonia LTE): On which cellular modules does the panel need the cloud disconnected during a voice call, and does the LTE module need it? The manual states it only for the 2G module.
- `cloud_disconnect_timeout` (Timeout notifica disconnessione da cloud (min)): What does the panel do when the cloud disconnect timeout expires (event log entry, SMS, keypad warning), and what is the factory value?

## Funzioni generali (general_functions)

- `battery_central` (Batteria centrale): What does the hidden 'panel battery' field (0 to 100) do on the panel, and may an installer change it?
- `battery_system` (Batteria sistema): What does the hidden 'system battery' field (0 to 100) do on the panel, and may an installer change it?

## Numero cifre codice (code_options)

- `digits` (Numero cifre codice): What happens to the codes already set when the digit count changes between 4 and 6 (are they converted, kept, or cleared)?

## Codici Utente (user_codes)

- `exclusion` (Abilitato ad escludere zone): How long does a zone exclusion made with a user code last (until the next disarm, or until it is removed by hand)?

## Uscite (outputs)

- `follow_output` (Segue uscita): Does an output with the event Follow output copy the state of the chosen output exactly, including its rest state and pulse mode?
- `follow_output_2` (Segue uscita): Does an output with the event Follow output copy the state of the chosen output exactly, including its rest state and pulse mode?
- `follow_output_3` (Segue uscita): Does an output with the event Follow output copy the state of the chosen output exactly, including its rest state and pulse mode?
- `follow_output_4` (Segue uscita): Does an output with the event Follow output copy the state of the chosen output exactly, including its rest state and pulse mode?
- `event_mode` (Modo evento): With several events on one output, does Or switch the output on when any event is active, and And only when all events are active at the same time?
- `load_type` (Tipo carico): Does the load type only set the name and icon of the load in the apps, or does it also change how the load control sheds it?
- `timed_by_zone` (Attivazione temporizzata da zona): On a Command output with timed activation by zone, which zones start the output: the zones of the selected areas? Does the output stay on for the Duration?

## Sensori su bus (bus_sensors)

- `serial_code` (Codice): What does the panel do with a bus sensor whose serial code is wrong or blank: does it report a bus fault or ignore the sensor?
- `pir_upper_sensitivity` (Sensibilità PIR Sup.): Does a higher PIR sensitivity widen the detection range or lower the detection threshold, and which value does the vendor recommend for a normal room?
- `pir_lower_sensitivity` (Sensibilità PIR Inf.): What does the lower infrared detect compared with the upper one?
- `microwave_range` (Portata): Does the microwave range percentage scale the detection distance?
- `alarm_logic` (Logica allarme): What does each alarm logic do: OR/AND, OR, AND PIR1, AND PIR2, AAP (what does it stand for) and PET (pet immunity)?
- `inertial_disabled` (Disabilita anti strappo inerziale): Does the inertial anti-tear function report a tamper when the sensor is moved, and is it a tamper or an alarm event on the panel?
- `microwave_disabled_when_disarmed` (Disabilita MW a impianto disinserito): Why switch off the microwave when disarmed, and does the sensor need a warm-up time after arming?
- `buzzer` (Funzione Buzzer): What does the sensor beep signal, and why is Disarmed the initial value?
- `microwave_disabled` (Disabilita MW): When the microwave is disabled, does the sensor still alarm on the infrared only, and does the Alarm logic still apply?
- `led_armed` (Funzionamento Led a impianto inserito): What does each LED value do: No, Alarm LED only (when does it flash) and Yes (does it flash on movement)?
- `led_disarmed` (Funzionamento Led a impianto disinserito): What does each LED value do: No, Alarm LED only (when does it flash) and Yes (does it flash on movement)?
- `bus_fault_report` (Gestione guasto bus): Does the bus fault management of a bus sensor work like that of a keypad: siren and calls when on, event log only when off?
- `aux_zone` (Zona Aux): Which zone number does the auxiliary input of a bus sensor use, and which sensor models have this input?

## Tastiere (keypads)

- `scenarios` (Scenari): Does this list set the scenarios that the keypad can run, like the scenario list of a user code?
- `areas` (Aree): Do the areas of a keypad limit the areas that it can arm and disarm?
- `smartweb_zones` (Zone SmartWeb): What does the SmartWeb zones option of a keypad entry do, and does it matter for real keypads?

## Inseritori (inserters)

- `areas` (Aree): What do the areas of the inserter do, besides the areas set for each LED?

## Programmatore orario (time_programs)

- `window_1_start_enabled` (Ora inizio): What does a time window do if only the start time or only the end time is set?
- `window_1_end_enabled` (Ora fine): What does a time window do if only the start time or only the end time is set?
- `window_1_start_zone` (Zona condizione inizio): What does the start condition zone of a time window do exactly: does the action wait, or is it skipped, if the zone is not at rest at the start time?
- `window_1_end_zone` (Zona condizione fine): What does the end condition zone of a time window do exactly: does the end action wait, or is it skipped, if the zone is not at rest at the end time?
- `window_2_start_enabled` (Ora inizio): What does a time window do if only the start time or only the end time is set?
- `window_2_end_enabled` (Ora fine): What does a time window do if only the start time or only the end time is set?
- `window_2_start_zone` (Zona condizione inizio): What does the start condition zone of a time window do exactly: does the action wait, or is it skipped, if the zone is not at rest at the start time?
- `window_2_end_zone` (Zona condizione fine): What does the end condition zone of a time window do exactly: does the end action wait, or is it skipped, if the zone is not at rest at the end time?

## Festivi (holidays)

- `start_enabled` (Data inizio): What does a holiday period do if the start date is not set but the end date is?

## Azioni degli scenari (scenario_actions)

- `scenario` (Scenario): The manual says the panel ignores a scenario started while another runs. Does a Scenario action inside a scenario work, and does it wait for the called scenario to finish?
- `duration` (Durata (sec)): The manual does not list the timed output action. Does the output turn off by itself after the duration, and is 240 seconds the real maximum?

## Ambienti (rooms)

- `programmed` (Programmato): Does an unprogrammed room really disappear from the Simplya keypad, Amicaweb and the app?
- `icon` (Icona): Which picture does each icon number show, and on which devices does the room icon appear?
- `map` (Mappa): What is the map number for, and which devices use it?
- `external_climate` (Esterno (2PIR+MW)): What does the external climate flag change on the keypad, Amicaweb or the app, and does the panel need it set by hand?
- `zones` (Zone): What do the zones of a room do: do they only group the sensors on the keypad and in the app, or do they change the alarm?
- `areas` (Aree): What do the areas of a room do: do they only group the areas on the keypad and in the app, or do they change arming?
