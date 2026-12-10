# Questions for the installer

The help text of these parameters is not confirmed by the vendor manual or by the vendor
code. Generated from src/open_amica_prog/helptext/*.toml by
`python -m open_amica_prog.helptext > docs/installer-questions.md`. Do not edit by hand.

## Zone (zones)

- `line_termination` (Terminazione): Confirm on the Amica 64 GSM: what does the panel report (alarm, tamper, fault) when the programmed termination does not match the sensor wiring?
- `eol_type` (Resistenze di bilanciamento EOL): Confirm on the Amica 64 GSM: what does the panel report when the programmed resistor set does not match the resistors fitted in the sensor?
- `eol_custom` (Resistenze di bilanciamento EOL): Confirm on the Amica 64 GSM: what range is allowed for the custom resistor, and what does the panel report on a mismatch?
- `timed_output_disarmed` (Attiva uscita temporizzata a impianto disinserito): Which outputs does this option start: the ones set as timed activation from zone? How are they tied to this zone?
- `timed_output_armed` (Attiva uscita temporizzata a impianto inserito): Which outputs does this option start: the ones set as timed activation from zone? How are they tied to this zone?

## Numeri telefonici (phone_numbers)

- `special_sms_events` (Eventi SMS speciali): What is the 14th special SMS event, shown here as 'arm/disarm failed'? The manual lists only 13 events.

## Comunicatore telefonico (communicator_settings)

- `anti_jammer` (Anti jammer su squillo): What do the anti-jammer levels High, Medium and Low change on the panel (call interval, number of retries)?
- `country` (Nazione): Confirm on the Amica 64 GSM: does the Country field change only the line tone detection, or also the dial rules or the voice language?

## Parametri ip di Centrale (ip_transmission)

- `cloud_connection` (Tipo connessione): What do the raw values 4 to 15 of the cloud connection type mean? The vendor program shows only 0 to 3.
- `cloud_disconnect_on_lte_voice` (Disconnessione cloud durante la fonia LTE): Confirm on the Amica 64 GSM: does the panel disconnect from the cloud for voice and SMS calls, with any cellular module?
- `cloud_disconnect_timeout` (Timeout notifica disconnessione da cloud (min)): What does the panel do when the cloud disconnect timeout expires (event log entry, SMS, keypad warning), and what is the factory value?

## Funzioni generali (general_functions)

- `battery_central` (Batteria centrale): What does the hidden 'panel battery' field (0 to 100) do on the panel, and may an installer change it?
- `battery_system` (Batteria sistema): What does the hidden 'system battery' field (0 to 100) do on the panel, and may an installer change it?

## Numero cifre codice (code_options)

- `digits` (Numero cifre codice): What happens to the codes already set when the digit count changes between 4 and 6 (are they converted, kept, or cleared)?

## Codici Utente (user_codes)

- `exclusion` (Abilitato ad escludere zone): Confirm on the Amica 64 GSM: does a zone exclusion by user code last until the next disarm, or until removed by hand?

## Uscite (outputs)

- `follow_output` (Segue uscita): Does an output with the event Follow output copy the state of the chosen output exactly, including its rest state and pulse mode?
- `follow_output_2` (Segue uscita): Does an output with the event Follow output copy the state of the chosen output exactly, including its rest state and pulse mode?
- `follow_output_3` (Segue uscita): Does an output with the event Follow output copy the state of the chosen output exactly, including its rest state and pulse mode?
- `follow_output_4` (Segue uscita): Does an output with the event Follow output copy the state of the chosen output exactly, including its rest state and pulse mode?
- `event_mode` (Modo evento): Confirm on the Amica 64 GSM: does Or switch the output on for any active event, and And only when all events are active together?
- `load_type` (Tipo carico): Does the load type also change how the load control sheds the load? The 2012 guide describes the same kind of field only as a grouping and an icon.
- `timed_by_zone` (Attivazione temporizzata da zona): On a Command output with timed activation by zone, which zones start the output: the zones of the selected areas? Does the output stay on for the Duration?

## Sensori su bus (bus_sensors)

- `serial_code` (Codice): What does the panel do with a bus sensor whose serial code is wrong or blank: does it report a bus fault or ignore the sensor?
- `microwave_disabled_when_disarmed` (Disabilita MW a impianto disinserito): Does the sensor need a warm-up time after arming when the microwave is disabled while disarmed?
- `buzzer` (Funzione Buzzer): Why is Disarmed the initial value of the sensor buzzer?
- `microwave_disabled` (Disabilita MW): When the microwave is disabled, does the Alarm logic setting still apply?
- `bus_fault_report` (Gestione guasto bus): Confirm on the Amica 64 GSM: does a bus fault count as a sensor tamper, with siren and calls only when the option is on?
- `aux_zone` (Zona Aux): Which zone number does the auxiliary input of a bus sensor use?

## Tastiere (keypads)

- `scenarios` (Scenari): Confirm on the Amica 64 GSM: does this list set the scenarios that the keypad shows and runs, as on the Amica 324 and 128?
- `areas` (Aree): Confirm on the Amica 64 GSM: do keypad areas limit what it arms, disarms and shows, and which codes can use it?
- `smartweb_zones` (Zone SmartWeb): Does the SmartWeb zones option of the keypad that Smartweb uses (address 6) enable the four built-in zones 49 to 52 of the Smartweb module?

## Inseritori (inserters)

- `areas` (Aree): Confirm on the Amica 64 GSM: do these areas go into alarm on tamper or bus fault of the reader?

## Sirene (sirens)

- `armed_state_signal` (Segnalazione stato inserito): Which of these modes does each bus siren model support, besides the Sirya BUS?
- `tone_2` (Tono (secondo gruppo)): Confirm on the Amica 64 GSM: does the panel use the second tone and area group of a bus siren, and for which alarms?
- `areas_2` (Aree (secondo gruppo)): Which sound plays when an area belongs to both groups of a bus siren?

## Espansioni ingressi (input_expanders)

- `areas` (Aree associate): Confirm on the Amica 64 GSM: do these areas go into alarm on tamper or bus fault of the module?

## Espansioni uscite (output_expanders)

- `areas` (Aree associate): Confirm on the Amica 64 GSM: do these areas go into alarm on tamper or bus fault of the module?

## Controllo carichi (load_control)

- `local_alert_duration` (Durata avviso locale): Confirm on the Amica 64 GSM: what is the real range of the local alert duration?

## Ricevitori radio (radio_receivers)

- `node` (Nodo): What does the node number of a radio receiver do, and does it depend on the receiver model?
- `areas` (Aree associate): Confirm on the Amica 64 GSM: do these areas go into alarm on tamper or bus fault of the receiver?

## Sensori radio (radio_sensors)

- `microwave_disabled_when_disarmed` (Disabilita MW a impianto disinserito): How long does the microwave need to wake up after arming?
- `ping_interval` (Intervallo di ping): What is the unit of the ping field (1 to 100, initial 25)? The CTW manuals give the interval as 12 s to 20 min, factory 300 s: is the field a count of 12-second steps?
- `repeater_number` (Numero ripetitore): What happens if the repeater entry with this number is empty?
- `aux_zone` (Utilizzo zona radio differente per ingresso AUX): How does the virtual zone number of the AUX input map to the hardware zones 129 to 192 of the Amica 64?
- `aux_pulses` (Numero impulsi ingresso AUX): How long is the observation window of the pulse count?

## Moduli domotici (radio_actuators)

- `ping_interval` (Intervallo di ping): What is the unit of the ping field (1 to 100, initial 25)? The CTW manuals give the interval as 12 s to 20 min, factory 300 s: is the field a count of 12-second steps?
- `repeater_number` (Numero ripetitore): What happens if the repeater entry with this number is empty?
- `function` (Funzione): What do the Function values change for the outputs of the other modules, besides the BUS DIN actuator?
- `temperature_offset` (Offset temperatura): In what unit is the temperature offset of the thermostat module, and is it applied to the measure or to the set point?
- `low_power` (Attivazione low power): Which motors need Low Power on the radio shutter modules? The Actuo Shutter CTW manual does not mention it.
- `aux_zone_1` (Zona Aux 1): How do the auxiliary inputs of an actuator module map to the zones of the panel?
- `pulse_zone_2` (Zona Pulse 2): How do the auxiliary inputs of an actuator module map to the zones of the panel?
- `aux_zone_2` (Zona Aux 2): How do the auxiliary inputs of an actuator module map to the zones of the panel?
- `out1_load_type` (Tipo carico (uscita 1)): Does the load type also change how the load control sheds the load? The 2012 guide describes the same kind of field only as a grouping and an icon.
- `out1_event_mode` (Modo evento (uscita 1)): Confirm on the Amica 64 GSM: does Or switch the output on for any active event, and And only when all events are active together?
- `out1_remote_load_activation` (Abilita comando remoto (uscita 1)): What does the remote load activation option of a load control output allow, and who can use it?
- `out1_timed_by_zone` (Attivazione temporizzata da zona (uscita 1)): On an actuator output with timed activation by zone, which zones start the output and for how long does it stay on?
- `out1_voltage` (Tensione di funzionamento (uscita 1)): Does the load control also use this voltage?
- `out1_areas` (Aree associate): What do the areas of an actuator output control, in addition to its events?
- `out2_load_type` (Tipo carico (uscita 2)): Does the load type also change how the load control sheds the load? The 2012 guide describes the same kind of field only as a grouping and an icon.
- `out2_event_mode` (Modo evento (uscita 2)): Confirm on the Amica 64 GSM: does Or switch the output on for any active event, and And only when all events are active together?
- `out2_remote_load_activation` (Abilita comando remoto (uscita 2)): What does the remote load activation option of a load control output allow, and who can use it?
- `out2_timed_by_zone` (Attivazione temporizzata da zona (uscita 2)): On an actuator output with timed activation by zone, which zones start the output and for how long does it stay on?
- `out2_voltage` (Tensione di funzionamento (uscita 2)): Does the load control also use this voltage?
- `out2_areas` (Aree associate): What do the areas of an actuator output control, in addition to its events?

## Sirene radio (radio_sirens)

- `volume` (Volume): Which siren models use this volume field and which use the PRO WT volume field?
- `volume_wt` (Volume): Which other WT siren models use this volume field, and which models use the base volume field?
- `ping_interval` (Intervallo di ping): What is the unit of the ping field (1 to 100, initial 25)? The CTW manuals give the interval as 12 s to 20 min, factory 300 s: is the field a count of 12-second steps?
- `repeater_number` (Numero ripetitore): What happens if the repeater entry with this number is empty?

## Ripetitori (radio_repeaters)

- `receiver` (Ricevitore): Is this the receiver that the repeater extends, and not the receiver of the devices that use the repeater? The manual of the RPT-868 PRO CTW is not public.
- `supervision` (Verifica connessione radio): Does the repeater supervision option follow the same rules as the supervision of sensors?

## Eventi uscite attuatori (radio_outputs)

- `event_1` (Tipo evento 1): Does an actuator output accept the Command event, and does it use the same event list as the wired outputs?
- `follow_output_1` (Segue uscita): Does an output with the event Follow output copy the state of the chosen output exactly, including its rest state and pulse mode?
- `event_2` (Tipo evento 2): Does an actuator output accept the Command event, and does it use the same event list as the wired outputs?
- `follow_output_2` (Segue uscita): Does an output with the event Follow output copy the state of the chosen output exactly, including its rest state and pulse mode?
- `event_3` (Tipo evento 3): Does an actuator output accept the Command event, and does it use the same event list as the wired outputs?
- `follow_output_3` (Segue uscita): Does an output with the event Follow output copy the state of the chosen output exactly, including its rest state and pulse mode?

## Programmatore orario (time_programs)

- `window_1_start_zone` (Zona condizione inizio): What does the start condition zone of a time window do exactly: does the action wait, or is it skipped, if the zone is not at rest at the start time?
- `window_1_end_zone` (Zona condizione fine): What does the end condition zone of a time window do exactly: does the end action wait, or is it skipped, if the zone is not at rest at the end time?
- `window_2_start_zone` (Zona condizione inizio): What does the start condition zone of a time window do exactly: does the action wait, or is it skipped, if the zone is not at rest at the start time?
- `window_2_end_zone` (Zona condizione fine): What does the end condition zone of a time window do exactly: does the end action wait, or is it skipped, if the zone is not at rest at the end time?

## Festivi (holidays)

- `start_enabled` (Data inizio): What does a holiday period do if the start date is not set but the end date is?

## Azioni degli scenari (scenario_actions)

- `scenario` (Scenario): Confirm on the Amica 64 GSM: does the Scenario action wait for the called scenario to end before it returns?
- `duration` (Durata (sec)): Confirm on the Amica 64 GSM: is 240 seconds the real maximum of the timed output action?

## Codici evento (event_codes)

- `code` (Codice evento): Confirm on the Amica 64 GSM: does the panel use the same fixed Contact ID table, and what do these twelve code fields set?

## Ambienti (rooms)

- `programmed` (Programmato): Does an unprogrammed room really disappear from the Simplya keypad, Amicaweb and the app?
- `icon` (Icona): Which picture does each icon number show, and on which devices does the room icon appear?
- `map` (Mappa): Confirm on the Amica 64 GSM: does the panel with firmware 6.8 support room maps, and which devices use the map number?
- `external_climate` (Esterno (2PIR+MW)): What does the external climate flag change on the keypad, Amicaweb or the app, and does the panel need it set by hand?
- `zones` (Zone): What do the zones of a room do: do they only group the sensors on the keypad and in the app, or do they change the alarm?
- `areas` (Aree): Confirm on the Amica 64 GSM: do the areas of a room change arming, or do they only tie the room to the areas?
