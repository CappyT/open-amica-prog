# Memory map

Source: vendor constants for the Amica 64 (one table, names with `V1`). Addresses and lengths in bytes.
The image is 21711 bytes. The panel is read in blocks of 238 bytes.

| Key | Address | Length | Label |
|---|---|---|---|
| zones | 402 | 5679 | Zone / Zones |
| special_alarms | 6081 | 18 | Allarmi speciali / Special alarms |
| communicator | 6099 | 417 | Comunicatore telefonico / Communicator |
| sms_messages | 6516 | 288 | Messaggi SMS / SMS messages |
| digital_transmission | 6804 | 240 | Trasmissione digitale / Digital transmission |
| general_functions | 7044 | 59 | Funzioni generali / General functions |
| codes | 7103 | 1993 | Codici / Codes |
| outputs | 9096 | 1596 | Uscite / Outputs |
| bus_modules | 10692 | 4347 | Moduli su bus / Bus modules |
| time_programs | 15039 | 1432 | Programmatore orario / Time programs |
| scenarios | 16471 | 1080 | Scenari / Scenarios |
| rooms | 17551 | 768 | Ambienti / Rooms |

Extra segments. The vendor tool reads them together with some sections:

| Key | Address | Length | Read with |
|---|---|---|---|
| header | 10 | 392 | bus_modules |
| clipsir | 18319 | 82 | communicator |
| zone_ex | 18401 | 1 | zones |
| siren_rf | 18402 | 33 | bus_modules |
| general_ex | 18435 | 256 | general_functions |
| ip_tx | 18691 | 399 | communicator, digital_transmission |
| modbus_ex | 19090 | 100 | bus_modules |
| sensor_bus | 19190 | 256 | zones, bus_modules |
| modbus_aux_ex | 19446 | 320 | bus_modules |
| zone_aux | 19766 | 398 | zones |
| output_aux | 20164 | 841 | outputs, bus_modules |
| radio_wt | 21005 | 706 | bus_modules |

Bytes 0 to 9 are the programming head (`PRG_HEAD`). Only a full read fetches them. The `header`
segment is bytes 10 to 401. Its last 8 bytes, 394 to 401, are `PRGMODPROG`: the segment that the
vendor tool writes for the bus modules.

## Read plan

- All 12 sections selected: one read, address 0, length 21711, 92 blocks.
- Fewer sections: each selected section plus its extra segments, each once, in address order.
  Each range is split into 238-byte blocks on its own.

## Version rule

The vendor constants have one set of addresses. The `V1` suffix is not the web version. No
address depends on the firmware or the web version. The firmware and web version only change the
size of the first status request and how the data is parsed.

The map is validated for Amica 64 GSM firmware 6.8, web version 1. The read loop refuses any other
firmware or web version with `UnsupportedVersionError`, before it reads memory.

## Measured on a real panel

Amica 64 GSM, firmware 6.8, hardware 1.0, web version 1, read over a remote network link:

- A full read takes 65 s to 71 s.
- Three consecutive full reads gave the same image. The panel did not change a byte by itself.
- A read with the programming header (`80 07`) gives the same image as a read without it.
- Reply byte 0 is the total frame length: 0x31 for the key frame, 0x0e for a status reply.
