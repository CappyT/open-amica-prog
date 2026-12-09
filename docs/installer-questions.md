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

## Sirene (sirens)

- `armed_state_signal` (Segnalazione stato inserito): What do the three armed state modes of a bus siren light exactly, and which modes does each siren model support?
- `tone_2` (Tono (secondo gruppo)): Is the second tone and area group of a bus siren used by the panel firmware, and which alarms use it?
- `areas_2` (Aree (secondo gruppo)): Which sound plays when an area belongs to both groups of a bus siren?
- `approach_regulation` (Regolazione avvicinamento): What does the approach regulation of a bus siren do, and what does each value from 1 to 7 change?
- `alarm_memory_signal` (Segnalazione memoria allarme): What does the alarm memory signal of a bus siren show, and for how long?
- `standby_signal` (Segnalazione stand-by): What does the standby signal of a bus siren show, and when does it appear?

## Espansioni ingressi (input_expanders)

- `areas` (Aree associate): What do the areas of an input expander control, since the zones carry their own areas?

## Espansioni uscite (output_expanders)

- `areas` (Aree associate): What do the areas of an output expander control, since the outputs carry their own events?

## Controllo carichi (load_control)

- `local_alert_duration` (Durata avviso locale): What is the real range of the local alert duration of the load control?

## Priorità carichi (load_priorities)

- `manual_only` (Distaccabile solo manualmente): Does this option mean that the load is never shed automatically, as the vendor name suggests?

## Chiavi (keys)

- `inserter_1_scenario` (Scenario (inseritore 1)): The manual says the key runs the scenario programmed on the inserter. How does an inserter link to a scenario, since its LED types have no scenario function?
- `inserter_2_scenario` (Scenario (inseritore 2)): The manual says the key runs the scenario programmed on the inserter. How does an inserter link to a scenario, since its LED types have no scenario function?
- `inserter_3_scenario` (Scenario (inseritore 3)): The manual says the key runs the scenario programmed on the inserter. How does an inserter link to a scenario, since its LED types have no scenario function?
- `inserter_4_scenario` (Scenario (inseritore 4)): The manual says the key runs the scenario programmed on the inserter. How does an inserter link to a scenario, since its LED types have no scenario function?
- `inserter_5_scenario` (Scenario (inseritore 5)): The manual says the key runs the scenario programmed on the inserter. How does an inserter link to a scenario, since its LED types have no scenario function?
- `inserter_6_scenario` (Scenario (inseritore 6)): The manual says the key runs the scenario programmed on the inserter. How does an inserter link to a scenario, since its LED types have no scenario function?
- `inserter_7_scenario` (Scenario (inseritore 7)): The manual says the key runs the scenario programmed on the inserter. How does an inserter link to a scenario, since its LED types have no scenario function?
- `inserter_8_scenario` (Scenario (inseritore 8)): The manual says the key runs the scenario programmed on the inserter. How does an inserter link to a scenario, since its LED types have no scenario function?

## Ricevitori radio (radio_receivers)

- `node` (Nodo): What does the node number of a radio receiver do, and does it depend on the receiver model?
- `areas` (Aree associate): What do the areas of a radio receiver control, since the zones carry their own areas?

## Sensori radio (radio_sensors)

- `microwave_disabled` (Disabilita MW): Which sensor models support the disable microwave option, and does it apply always or only in some states?
- `microwave_disabled_when_disarmed` (Disabilita MW a impianto disinserito): What does the disable microwave when disarmed option do exactly, and how long does the microwave need to wake up?
- `inertial_disabled` (Disabilita anti strappo inerziale): What does the inertial anti-tear detect, and which sensor models have it?
- `ping_interval` (Intervallo di ping): How do the ping interval and the number of missed pings change the battery life and the time to report a lost device?
- `repeater` (Utilizza ripetitore): How does a sensor choose between the receiver and a repeater, and does the repeater also need its own receiver number?
- `repeater_number` (Numero ripetitore): Is the repeater number the position in the repeater table, and what happens if that repeater is empty?
- `aux_zone` (Utilizzo zona radio differente per ingresso AUX): How does the auxiliary input zone number of a radio sensor map to the hardware zones from 129 to 192?
- `main_input` (Abilita reed interno/ingresso EXT): Does this option choose between the internal reed and the external input, or does it enable both?
- `aux_pulses` (Numero impulsi ingresso AUX): Which pulse count suits a shutter sensor, and is the count taken within a fixed time window?
- `microwave_range` (Sensibilità di rivelazione MW): Is the microwave range a percentage with ten steps, as the stored value suggests?
- `sleep_time` (Tempo inibizione): What does the inhibit time do after an alarm: does the sensor stay silent for that time, and does it save battery?
- `tauro_sleep_time` (Tempo inibizione): What does the inhibit time do after an alarm: does the sensor stay silent for that time, and does it save battery?
- `buzzer` (Abilita buzzer): When does the buzzer of the Praesidio sound, and for how long?

## Moduli domotici (radio_actuators)

- `ping_interval` (Intervallo di ping): How do the ping interval and the number of missed pings change the battery life and the time to report a lost device?
- `repeater_number` (Numero ripetitore): Is the repeater number the position in the repeater table, and what happens if that repeater is empty?
- `function` (Funzione): What does each function value change for the outputs of a module, and which models use it?
- `temperature_offset` (Offset temperatura): In what unit is the temperature offset of the thermostat module, and is it applied to the measure or to the set point?
- `low_power` (Attivazione low power): What does the low power option do for a shutter module, and which motors need it?
- `aux_keys` (Funzione tasti Aux): Does central open and close mean that the key moves all the shutters of the installation?
- `aux_zone_1` (Zona Aux 1): How do the auxiliary inputs of an actuator module map to the zones of the panel?
- `pulse_zone_2` (Zona Pulse 2): How do the auxiliary inputs of an actuator module map to the zones of the panel?
- `aux_zone_2` (Zona Aux 2): How do the auxiliary inputs of an actuator module map to the zones of the panel?
- `out1_load_type` (Tipo carico (uscita 1)): Does the load type only set the name and icon of the load in the apps, or does it also change how the load control sheds it?
- `out1_event_mode` (Modo evento (uscita 1)): With several events on one output, does Or switch the output on when any event is active, and And only when all events are active at the same time?
- `out1_remote_load_activation` (Abilita comando remoto (uscita 1)): What does the remote load activation option of a load control output allow, and who can use it?
- `out1_timed_by_zone` (Attivazione temporizzata da zona (uscita 1)): On an actuator output with timed activation by zone, which zones start the output and for how long does it stay on?
- `out1_voltage` (Tensione di funzionamento (uscita 1)): What does the voltage field of an actuator output do, and is it used by the load control?
- `out1_areas` (Aree associate): What do the areas of an actuator output control, in addition to its events?
- `out2_load_type` (Tipo carico (uscita 2)): Does the load type only set the name and icon of the load in the apps, or does it also change how the load control sheds it?
- `out2_event_mode` (Modo evento (uscita 2)): With several events on one output, does Or switch the output on when any event is active, and And only when all events are active at the same time?
- `out2_remote_load_activation` (Abilita comando remoto (uscita 2)): What does the remote load activation option of a load control output allow, and who can use it?
- `out2_timed_by_zone` (Attivazione temporizzata da zona (uscita 2)): On an actuator output with timed activation by zone, which zones start the output and for how long does it stay on?
- `out2_voltage` (Tensione di funzionamento (uscita 2)): What does the voltage field of an actuator output do, and is it used by the load control?
- `out2_areas` (Aree associate): What do the areas of an actuator output control, in addition to its events?

## Sirene radio (radio_sirens)

- `armed_state_signal` (Segnalazione stato inserito): What do the three armed state modes of a radio siren light exactly?
- `volume` (Volume): Which siren models use this volume field and which use the PRO WT volume field?
- `volume_wt` (Volume): Which siren models use this volume field and which use the base volume field?
- `ping_interval` (Intervallo di ping): How do the ping interval and the number of missed pings change the battery life and the time to report a lost device?
- `repeater` (Utilizza ripetitore): How does a siren choose between the receiver and a repeater, and does the repeater also need its own receiver number?
- `repeater_number` (Numero ripetitore): Is the repeater number the position in the repeater table, and what happens if that repeater is empty?

## Ripetitori (radio_repeaters)

- `serial_code` (Codice): Does the manual describe the repeater, and how do the devices learn which repeater to use?
- `receiver` (Ricevitore): Does a repeater use its own receiver number, or the receiver of the devices that use it?
- `supervision` (Verifica connessione radio): Does the repeater supervision option follow the same rules as the supervision of sensors?

## Eventi uscite attuatori (radio_outputs)

- `event_1` (Tipo evento 1): Does an actuator output accept the Command event, and does it use the same event list as the wired outputs?
- `follow_output_1` (Segue uscita): Does an output with the event Follow output copy the state of the chosen output exactly, including its rest state and pulse mode?
- `event_2` (Tipo evento 2): Does an actuator output accept the Command event, and does it use the same event list as the wired outputs?
- `follow_output_2` (Segue uscita): Does an output with the event Follow output copy the state of the chosen output exactly, including its rest state and pulse mode?
- `event_3` (Tipo evento 3): Does an actuator output accept the Command event, and does it use the same event list as the wired outputs?
- `follow_output_3` (Segue uscita): Does an output with the event Follow output copy the state of the chosen output exactly, including its rest state and pulse mode?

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

## Codici evento (event_codes)

- `code` (Codice evento): What are the twelve event codes at this place used for, and which events do they stand for?

## Ambienti (rooms)

- `programmed` (Programmato): Does an unprogrammed room really disappear from the Simplya keypad, Amicaweb and the app?
- `icon` (Icona): Which picture does each icon number show, and on which devices does the room icon appear?
- `map` (Mappa): What is the map number for, and which devices use it?
- `external_climate` (Esterno (2PIR+MW)): What does the external climate flag change on the keypad, Amicaweb or the app, and does the panel need it set by hand?
- `zones` (Zone): What do the zones of a room do: do they only group the sensors on the keypad and in the app, or do they change the alarm?
- `areas` (Aree): What do the areas of a room do: do they only group the areas on the keypad and in the app, or do they change arming?
