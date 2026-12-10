# Panel test plan

Tests for the parameters whose help text is still unverified. The test ideas come from the public manual review.

- A read test does not change the programming. It reads a value or watches the behaviour.
- A write test changes one parameter. Do it only with the owner present. Restore the original value afterwards.

## Zone (zones)

- `line_termination` (Terminazione): write - On a spare zone, wire a sensor as NC, program double balance (and the reverse), open and close the contact and read the zone state/event log.
- `eol_type` (Resistenze di bilanciamento EOL): write - Fit 1K/820 resistors on a zone, program the Standard set (and the reverse), and read the zone state and event log.
- `eol_custom` (Resistenze di bilanciamento EOL): write - Program a custom RBIL, fit a different resistor, read the zone state; try the auto-learn on an input expander.
- `timed_output_disarmed` (Attiva uscita temporizzata a impianto disinserito): write - Program an output with timed activation from zone, enable the option on a zone, trigger the zone disarmed and watch which output runs and for how long.
- `timed_output_armed` (Attiva uscita temporizzata a impianto inserito): write - Same test as the disarmed option, with the panel armed on the areas of the zone.

## Numeri telefonici (phone_numbers)

- `special_sms_events` (Eventi SMS speciali): read - Read the special SMS event list in the vendor program and on the keypad menu; enable event 14 on a test number and provoke an arm failure.

## Comunicatore telefonico (communicator_settings)

- `anti_jammer` (Anti jammer su squillo): write - Change the level and measure the interval of the ring-only calls with a second SIM.
- `country` (Nazione): write - Change the country, check line detection on the PSTN input and the voice language of the messages.

## Parametri ip di Centrale (ip_transmission)

- `cloud_connection` (Tipo connessione): read - Read the raw value of the field in the panel and test which connection path is used for values above 3.
- `cloud_disconnect_on_lte_voice` (Disconnessione cloud durante la fonia LTE): read - With the cloud connection up, start a test voice or SMS call and watch the cloud state in the app during the call.
- `cloud_disconnect_timeout` (Timeout notifica disconnessione da cloud (min)): write - Set a short timeout, disconnect the cloud and see whether an SMS, event log entry or keypad warning appears.

## Funzioni generali (general_functions)

- `battery_central` (Batteria centrale): read - Read the field on a panel with a known battery state and watch the battery anomaly output while changing it.
- `battery_system` (Batteria sistema): read - Read the field and compare with the CENT BATT / SYS BATT battery state of the panel.

## Numero cifre codice (code_options)

- `digits` (Numero cifre codice): write - Set a test user code, switch 4 to 6 digits (back up first) and try to log in with the old code.

## Codici Utente (user_codes)

- `exclusion` (Abilitato ad escludere zone): write - Exclude a zone with a user code, arm, disarm and read whether the zone is still excluded.

## Uscite (outputs)

- `follow_output` (Segue uscita): write - Program output B as Follow output of output A with different rest state and pulse mode, trigger A and measure B.
- `follow_output_2` (Segue uscita): write - Program output B as Follow output of output A with different rest state and pulse mode, trigger A and measure B.
- `follow_output_3` (Segue uscita): write - Program output B as Follow output of output A with different rest state and pulse mode, trigger A and measure B.
- `follow_output_4` (Segue uscita): write - Program output B as Follow output of output A with different rest state and pulse mode, trigger A and measure B.
- `event_mode` (Modo evento): write - Put two events on one output with Or, then And, and trigger one then both events.
- `load_type` (Tipo carico): write - Change the load type on a load-control output, overload the threshold and see whether the shed order changes.
- `timed_by_zone` (Attivazione temporizzata da zona): write - Enable timed activation by zone on an output, trigger zones inside and outside the selected areas and time the output.

## Sensori su bus (bus_sensors)

- `serial_code` (Codice): read - Program a wrong serial on a spare bus sensor entry and read the bus-fault state and event log.
- `microwave_disabled_when_disarmed` (Disabilita MW a impianto disinserito): read - Arm the system and walk in front of the sensor immediately and after a delay to see when MW detection starts.
- `buzzer` (Funzione Buzzer): read - Walk in front of the sensor armed and disarmed with each setting and listen.
- `microwave_disabled` (Disabilita MW): write - Disable MW, set logic OR/AND and test with a movement that only MW sees.
- `bus_fault_report` (Gestione guasto bus): read - Compare the stored value of the option with the event log after a bus sensor is unplugged at a service visit.
- `aux_zone` (Zona Aux): read - Enable the AUX of a Velar BUS entry and read which zone appears in the zone table.

## Tastiere (keypads)

- `scenarios` (Scenari): read - Read the scenario list of each keypad and check which scenarios the keypad shows.
- `areas` (Aree): read - Read the areas of each keypad, then try to arm and disarm an area outside the list from that keypad.
- `smartweb_zones` (Zone SmartWeb): read - Toggle the option on keypad 6 with and without a Smartweb and read the zone table.

## Inseritori (inserters)

- `areas` (Aree): read - Read the areas of the inserter, then open its cover with the system armed and check which areas go into alarm.

## Sirene (sirens)

- `armed_state_signal` (Segnalazione stato inserito): read - Select each mode and watch the siren; try the same on the indoor siren.
- `tone_2` (Tono (secondo gruppo)): read - Read the second tone and the second area group of a bus siren, then check which tone sounds for an alarm in a second group area.
- `areas_2` (Aree (secondo gruppo)): write - Put one area in both groups with different tones and trigger an alarm on it.

## Espansioni ingressi (input_expanders)

- `areas` (Aree associate): read - Read the areas of the module, then open its tamper and check which areas go into alarm.

## Espansioni uscite (output_expanders)

- `areas` (Aree associate): read - Read the areas of the module, then open its tamper and check which areas go into alarm.

## Controllo carichi (load_control)

- `local_alert_duration` (Durata avviso locale): write - Enter large values and read what the vendor program accepts, then time the beep.

## Ricevitori radio (radio_receivers)

- `node` (Nodo): read - Read the node value with receivers of different models (RT-868 and RT-868 Pro CTW) and check whether it follows the DIP address.
- `areas` (Aree associate): read - Read the areas of the receiver, then open its tamper and check which areas go into alarm.

## Sensori radio (radio_sensors)

- `ping_interval` (Intervallo di ping): read - Read the ping value of a CTW device with the vendor program and with this app, and compare the interval the vendor program shows in seconds with the raw field value.
- `microwave_disabled_when_disarmed` (Disabilita MW a impianto disinserito): read - Arm and move in front of the sensor at fixed delays to time the MW wake-up.
- `repeater_number` (Numero ripetitore): write - Point a sensor to an empty repeater number and read whether the sensor is still received.
- `aux_zone` (Utilizzo zona radio differente per ingresso AUX): read - Enable a separate AUX zone on one sensor and read which hardware zone reacts.
- `aux_pulses` (Numero impulsi ingresso AUX): write - Set several counts and measure how many shutter movements trigger the zone.

## Moduli domotici (radio_actuators)

- `ping_interval` (Intervallo di ping): read - Read the ping value of a CTW device with the vendor program and with this app, and compare the interval the vendor program shows in seconds with the raw field value.
- `repeater_number` (Numero ripetitore): write - Point a sensor to an empty repeater number and read whether the sensor is still received.
- `function` (Funzione): read - Select each function on a test actuator and read which output options appear.
- `temperature_offset` (Offset temperatura): write - Set an offset, compare the displayed temperature with a reference and check whether the set point moves.
- `low_power` (Attivazione low power): write - Enable it on a radio shutter module, measure the motor travel time and current.
- `aux_zone_1` (Zona Aux 1): read - Enable the zone on an actuator input, activate the input and read which zone changes.
- `pulse_zone_2` (Zona Pulse 2): read - Enable the zone on an actuator input, activate the input and read which zone changes.
- `aux_zone_2` (Zona Aux 2): read - Enable the zone on an actuator input, activate the input and read which zone changes.
- `out1_load_type` (Tipo carico (uscita 1)): write - Change the load type on a load-control output, overload the threshold and see whether the shed order changes.
- `out1_event_mode` (Modo evento (uscita 1)): write - Put two events on one output with Or, then And, and trigger one then both events.
- `out1_remote_load_activation` (Abilita comando remoto (uscita 1)): write - Enable it on a load-control output and try to restore the load from the app and from voice/SMS.
- `out1_timed_by_zone` (Attivazione temporizzata da zona (uscita 1)): write - Enable timed activation by zone on an output, trigger zones inside and outside the selected areas and time the output.
- `out1_voltage` (Tensione di funzionamento (uscita 1)): read - Change the voltage and read the power shown on a Simplya keypad.
- `out1_areas` (Aree associate): write - Associate areas to an actuator output and test whether arming those areas changes the output.
- `out2_load_type` (Tipo carico (uscita 2)): write - Change the load type on a load-control output, overload the threshold and see whether the shed order changes.
- `out2_event_mode` (Modo evento (uscita 2)): write - Put two events on one output with Or, then And, and trigger one then both events.
- `out2_remote_load_activation` (Abilita comando remoto (uscita 2)): write - Enable it on a load-control output and try to restore the load from the app and from voice/SMS.
- `out2_timed_by_zone` (Attivazione temporizzata da zona (uscita 2)): write - Enable timed activation by zone on an output, trigger zones inside and outside the selected areas and time the output.
- `out2_voltage` (Tensione di funzionamento (uscita 2)): read - Change the voltage and read the power shown on a Simplya keypad.
- `out2_areas` (Aree associate): write - Associate areas to an actuator output and test whether arming those areas changes the output.

## Sirene radio (radio_sirens)

- `ping_interval` (Intervallo di ping): read - Read the ping value of a CTW device with the vendor program and with this app, and compare the interval the vendor program shows in seconds with the raw field value.
- `volume` (Volume): read - Open a base-type radio siren entry and note which models list the field; test the sound level.
- `volume_wt` (Volume): read - Check the volume field on a Mini Sirya Indoor entry.
- `repeater_number` (Numero ripetitore): write - Point a sensor to an empty repeater number and read whether the sensor is still received.

## Ripetitori (radio_repeaters)

- `receiver` (Ricevitore): read - Read the receiver field of a repeater with two receivers present.
- `supervision` (Verifica connessione radio): read - Disconnect a repeater and see whether the lost-connection alarm and timing match the sensors (default 3 pings).

## Eventi uscite attuatori (radio_outputs)

- `event_1` (Tipo evento 1): read - Open the event drop-down of a wired output and of an actuator output and compare.
- `follow_output_1` (Segue uscita): write - Program output B as Follow output of output A with different rest state and pulse mode, trigger A and measure B.
- `event_2` (Tipo evento 2): read - Open the event drop-down of a wired output and of an actuator output and compare.
- `follow_output_2` (Segue uscita): write - Program output B as Follow output of output A with different rest state and pulse mode, trigger A and measure B.
- `event_3` (Tipo evento 3): read - Open the event drop-down of a wired output and of an actuator output and compare.
- `follow_output_3` (Segue uscita): write - Program output B as Follow output of output A with different rest state and pulse mode, trigger A and measure B.

## Programmatore orario (time_programs)

- `window_1_start_zone` (Zona condizione inizio): write - Set a condition zone open at start time and see whether the action runs, waits or is skipped.
- `window_1_end_zone` (Zona condizione fine): write - Set a condition zone open at end time and see whether the end action runs, waits or is skipped.
- `window_2_start_zone` (Zona condizione inizio): write - Set a condition zone open at start time and see whether the action runs, waits or is skipped.
- `window_2_end_zone` (Zona condizione fine): write - Set a condition zone open at end time and see whether the end action runs, waits or is skipped.

## Festivi (holidays)

- `start_enabled` (Data inizio): write - Program only the end date and check whether the time programs are blocked.

## Azioni degli scenari (scenario_actions)

- `scenario` (Scenario): write - Build a test scenario that calls a second scenario and check the order of the actions and whether the first one waits.
- `duration` (Durata (sec)): write - Enter 300 s and read the stored value; time the output.

## Codici evento (event_codes)

- `code` (Codice evento): read - Read the twelve values from the panel and compare with the Contact ID table.

## Ambienti (rooms)

- `programmed` (Programmato): read - Unprogram one room and check Simplya keypad, Amicaweb and the app.
- `icon` (Icona): read - Cycle through the icon numbers and note the picture on each device.
- `map` (Mappa): read - Set a map number and look for it on keypad and app.
- `external_climate` (Esterno (2PIR+MW)): write - Set the flag and compare keypad, Amicaweb and app climate pages.
- `zones` (Zone): write - Associate a zone to a room, open the zone and see whether the alarm or only the grouping changes.
- `areas` (Aree): read - Read the areas of a room and compare them with the room shown on the keypad or in the app.
