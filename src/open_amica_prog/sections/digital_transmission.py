"""Digital transmission section: report format, central station numbers, event reports, IP.

Section `digital_transmission` starts at 6804, 240 bytes: peripheral code, format and options,
4 central station numbers, 3 numbers allowed to query the panel, then the alarm report and the
restore report of 55 bytes each. The IP parameters are in the extra segment `ip_tx` from 18691.
"""

from .communicator_codecs import choice, hex_param, members, number_param, param
from .model import Bits, Kind, Table

SECTION = "digital_transmission"
BASE = 6804
NUMBER_LEN = 16
CENTRAL_NUMBERS = BASE + 6
QUERY_NUMBERS = CENTRAL_NUMBERS + 4 * NUMBER_LEN
REPORT_ALARM = BASE + 130
REPORT_SIZE = 55
REPORT_RESTORE = REPORT_ALARM + REPORT_SIZE
IP = 18691
IP_ENDPOINT = 80
IP_TEXT = 78

FORMAT_NONE, FORMAT_CONTACT_ID, FORMAT_MULTILINK, FORMAT_COMBIVOX_IP, FORMAT_SIA_IP = range(5)
_IP_FORMATS = (FORMAT_COMBIVOX_IP, FORMAT_SIA_IP)


def _at(offset: int, **bits: int):
    return lambda _i: Bits(BASE + offset, **bits)


def _is_ip(values) -> bool:
    return values["data_format"] in _IP_FORMATS


DIGITAL_TRANSMISSION_SETTINGS = Table(
    key="digital_transmission_settings",
    section=SECTION,
    label_it="Parametri trasmissione digitale",
    plain_it="Come la centrale manda i report alla vigilanza",
    label_en="Digital transmission parameters",
    count=1,
    params=(
        hex_param(
            "peripheral_code",
            "Codice periferica",
            "Codice con cui la vigilanza riconosce la centrale",
            "Peripheral code",
            _at(0, size=3),
            blank_when_unset=False,
            sensitive=True,
        ),
        param(
            "data_format",
            "Formato dati",
            "Protocollo usato per i report",
            "Data format",
            Kind.ENUM,
            _at(3, shift=4, width=4),
            choices=(
                choice(FORMAT_NONE, "Nessuno", "Nessun report", "None"),
                choice(FORMAT_CONTACT_ID, "Contact ID", "Contact ID", "Contact ID"),
                choice(FORMAT_MULTILINK, "Multilink", "Multilink", "Multilink"),
                choice(FORMAT_COMBIVOX_IP, "Combivox IP", "Combivox IP", "Combivox IP"),
                choice(FORMAT_SIA_IP, "SIA IP", "SIA IP", "SIA IP"),
            ),
        ),
        param(
            "call_attempts",
            "Tentativi chiamate dati",
            "Quante volte riprova a mandare un report",
            "Data call attempts",
            Kind.INT,
            _at(3, width=4),
            minimum=1,
            maximum=9,
        ),
        param(
            "gsm_link_type",
            "Trasmissione dati via GSM",
            "Protocollo usato sul GSM",
            "GSM data link",
            Kind.ENUM,
            _at(4, width=1),
            choices=(
                choice(0, "Standard", "Standard", "Standard"),
                choice(1, "Multilink", "Multilink", "Multilink"),
            ),
            applies=lambda v: not _is_ip(v),
        ),
        param(
            "always_via_gsm",
            "Trasmissione sempre via cellulare",
            "Manda i report sempre sul GSM",
            "Always transmit via GSM",
            Kind.BOOL,
            _at(4, shift=1, width=1),
            applies=lambda v: not _is_ip(v),
        ),
        param(
            "ip_via_web_module",
            "Abilita trasmissione Ip via modulo web",
            "Manda i report anche dalla rete LAN",
            "IP transmission via web module",
            Kind.BOOL,
            _at(4, width=1),
            applies=_is_ip,
        ),
        param(
            "ip_via_gprs",
            "Abilita trasmissione Ip via GPRS",
            "Manda i report anche dal GSM",
            "IP transmission via GPRS",
            Kind.BOOL,
            _at(4, shift=1, width=1),
            applies=_is_ip,
        ),
        param(
            "ip_timestamp",
            "Abilita invio timestamp",
            "Aggiunge data e ora a ogni report",
            "Send timestamp",
            Kind.BOOL,
            _at(4, shift=2, width=1),
            applies=lambda v: v["data_format"] == FORMAT_SIA_IP,
        ),
        param(
            "sia_ip_format",
            "Formato dati SIA IP",
            "Codifica degli eventi nel protocollo SIA IP",
            "SIA IP data format",
            Kind.ENUM,
            _at(4, shift=3, width=1),
            choices=(
                choice(0, "Ademco CID", "Ademco CID", "Ademco CID"),
                choice(1, "SIA-DCS", "SIA-DCS", "SIA-DCS"),
            ),
            applies=lambda v: v["data_format"] == FORMAT_SIA_IP,
        ),
        param(
            "periodic_test_hours",
            "Intervallo test periodico (ore)",
            "Ogni quante ore manda il test di sopravvivenza",
            "Periodic test interval",
            Kind.INT,
            _at(5),
            minimum=0,
            maximum=255,
            unit="h",
            applies=lambda v: not _is_ip(v),
        ),
        param(
            "periodic_test_steps",
            "Intervallo test periodico (min)",
            "Ogni quanti gruppi da 5 minuti manda il test di sopravvivenza",
            "Periodic test interval",
            Kind.INT,
            _at(5),
            minimum=0,
            maximum=255,
            unit="x 5 min",
            applies=_is_ip,
        ),
    ),
)

CENTRAL_NUMBER_TABLE = Table(
    key="central_numbers",
    section=SECTION,
    label_it="Numeri telefonici di centrale",
    plain_it="Numeri della vigilanza",
    label_en="Central station numbers",
    count=4,
    params=(
        number_param(
            "number",
            "Numero di telefono",
            "Numero della vigilanza che riceve i report",
            "Telephone number",
            lambda i: Bits(CENTRAL_NUMBERS + NUMBER_LEN * i, size=NUMBER_LEN),
        ),
    ),
)

REMOTE_QUERY_NUMBERS = Table(
    key="remote_query_numbers",
    section=SECTION,
    label_it="Numeri abilitati all'interrogazione remota",
    plain_it="Numeri che possono interrogare la centrale",
    label_en="Numbers allowed to query the panel",
    count=3,
    params=(
        number_param(
            "number",
            "Numero di telefono",
            "Numero che può interrogare la centrale",
            "Telephone number",
            lambda i: Bits(QUERY_NUMBERS + NUMBER_LEN * i, size=NUMBER_LEN),
        ),
    ),
)

_REPORT_FLAGS: tuple[tuple[str, str, str, str, int, int], ...] = (
    ("arm_total", "Ins. totale", "Inserimento di tutto l'impianto", "Total arm", 52, 0),
    ("low_battery", "Batteria scarica", "Batteria scarica", "Low battery", 52, 1),
    ("mains_loss", "Assenza rete", "Corrente di rete assente", "Mains loss", 52, 2),
    ("robbery", "Rapina", "Rapina", "Robbery", 52, 3),
    ("duress", "Coercizione", "Codice di coercizione", "Duress", 52, 4),
    ("line_loss", "Assenza linea", "Linea telefonica assente", "Line loss", 52, 5),
    ("general_fault", "Avaria generale", "Guasto generale", "General fault", 52, 6),
    ("gsm_fault", "Anomalia GSM", "Guasto del modulo GSM", "GSM fault", 52, 7),
    (
        "tamper_keypads",
        "Manomissione tastiere",
        "Manomissione di una tastiera",
        "Keypad tamper",
        53,
        0,
    ),
    (
        "tamper_input_expanders",
        "Manomissione espansioni ingressi",
        "Manomissione di un'espansione ingressi",
        "Input expander tamper",
        53,
        1,
    ),
    (
        "tamper_output_expanders",
        "Manomissione espansioni uscite",
        "Manomissione di un'espansione uscite",
        "Output expander tamper",
        53,
        2,
    ),
    (
        "tamper_power_supplies",
        "Manomissione alimentatori",
        "Manomissione di un alimentatore",
        "Power supply tamper",
        53,
        3,
    ),
    (
        "tamper_receivers",
        "Manomissione ricevitori",
        "Manomissione di un ricevitore",
        "Receiver tamper",
        53,
        4,
    ),
    ("tamper_sirens", "Manomissione sirene", "Manomissione di una sirena", "Siren tamper", 53, 5),
    (
        "tamper_inserters",
        "Manomissione inseritori",
        "Manomissione di un inseritore",
        "Inserter tamper",
        53,
        6,
    ),
    ("tamper_panel", "Manomissione centrale", "Manomissione della centrale", "Panel tamper", 53, 7),
)


def _report_table(
    key: str, base: int, label: tuple[str, str, str], areas: tuple[str, str, str], with_test: bool
) -> Table:
    def at(offset: int, **bits: int):
        return lambda _i: Bits(base + offset, **bits)

    params = [
        param(
            "zones",
            "Report zone",
            "Zone che fanno partire il report",
            "Zone report",
            Kind.BITSET,
            at(0, size=25),
        ),
        param(
            "zone_tampers",
            "Manomissione zone",
            "Zone di cui segnala la manomissione",
            "Zone tamper report",
            Kind.BITSET,
            at(25, size=25),
        ),
        param(
            "areas",
            *areas,
            Kind.BITSET,
            at(50),
            choices=members("Area", "Area", "Area", 8),
        ),
    ]
    params += [
        param(k, it, plain, en, Kind.BOOL, at(offset, shift=bit, width=1))
        for k, it, plain, en, offset, bit in _REPORT_FLAGS
    ]
    if with_test:
        params.append(
            param(
                "periodic_test",
                "Test periodico",
                "Manda il test di sopravvivenza",
                "Periodic test",
                Kind.BOOL,
                at(54, width=1),
            )
        )
    return Table(
        key=key,
        section=SECTION,
        label_it=label[0],
        plain_it=label[1],
        label_en=label[2],
        count=1,
        params=tuple(params),
    )


REPORT_ALARM_EVENTS = _report_table(
    "report_alarm_events",
    REPORT_ALARM,
    (
        "Trasmissione digitale - report allarmi",
        "Eventi segnalati alla vigilanza quando succedono",
        "Alarm event reports",
    ),
    ("Disinserimento", "Segnala il disinserimento delle aree", "Disarm"),
    with_test=True,
)

REPORT_RESTORE_EVENTS = _report_table(
    "report_restore_events",
    REPORT_RESTORE,
    (
        "Trasmissione digitale - report ripristini",
        "Eventi segnalati alla vigilanza quando rientrano",
        "Restore event reports",
    ),
    ("Inserimento", "Segnala l'inserimento delle aree", "Arm"),
    with_test=False,
)


def _ip(offset: int, **bits: int):
    return lambda _i: Bits(IP + offset, **bits)


def _endpoint_params(prefix: str, name: tuple[str, str, str], offset: int, **extra):
    port_it, port_plain, port_en = name
    return (
        param(
            f"{prefix}_address",
            f"Indirizzo IP {port_it}",
            f"Indirizzo del server {port_plain}",
            f"{port_en} address",
            Kind.TEXT,
            _ip(offset + 2, size=IP_TEXT),
            **extra,
        ),
        param(
            f"{prefix}_port",
            f"Porta {port_it}",
            f"Porta del server {port_plain}",
            f"{port_en} port",
            Kind.INT,
            _ip(offset, size=2),
            minimum=0,
            maximum=65535,
            **extra,
        ),
    )


IP_TRANSMISSION = Table(
    key="ip_transmission",
    section=SECTION,
    label_it="Parametri ip di Centrale",
    plain_it="Server IP e cloud",
    label_en="IP transmission parameters",
    count=1,
    params=(
        *_endpoint_params("center_1", ("centrale 1", "della vigilanza 1", "Central station 1"), 0),
        *_endpoint_params("center_2", ("centrale 2", "della vigilanza 2", "Central station 2"), 80),
        param(
            "gprs_apn",
            "APN GPRS",
            "Nome del punto di accesso dati della SIM",
            "GPRS APN",
            Kind.TEXT,
            _ip(160, size=IP_TEXT),
        ),
        *_endpoint_params("cloud", ("cloud", "cloud Combivox", "Cloud"), 238),
        param(
            "cloud_connection",
            "Tipo connessione",
            "Come la centrale si collega al cloud",
            "Cloud connection type",
            Kind.INT,
            _ip(318, width=4),
            minimum=0,
            maximum=15,
        ),
        param(
            "cloud_user_password",
            "Codice Utente di autenticazione alla connessione",
            "Codice utente per collegarsi al cloud",
            "Cloud user password",
            Kind.TEXT,
            _ip(319, size=16),
            sensitive=True,
        ),
        param(
            "cloud_technician_password",
            "Codice Tecnico di autenticazione alla connessione",
            "Codice tecnico per collegarsi al cloud",
            "Cloud technician password",
            Kind.TEXT,
            _ip(335, size=16),
            sensitive=True,
        ),
        param(
            "cloud_voice_delay",
            "Ritardo segnalazione allarme fonia (sec)",
            "Attesa prima della chiamata vocale se il cloud è collegato",
            "Voice alarm delay",
            Kind.INT,
            _ip(351),
            minimum=0,
            maximum=255,
            unit="s",
        ),
        param(
            "cloud_disconnect_on_lte_voice",
            "Disconnessione cloud durante la fonia LTE",
            "Scollega il cloud mentre la chiamata vocale usa la rete LTE",
            "Cloud disconnect during LTE voice",
            Kind.BOOL,
            _ip(352, width=1),
        ),
        param(
            "cloud_disconnect_timeout",
            "Timeout notifica disconnessione da cloud (min)",
            "Dopo quanti minuti segnala che il cloud non risponde",
            "Cloud disconnect notice timeout",
            Kind.INT,
            _ip(353),
            minimum=1,
            maximum=30,
            unit="min",
        ),
    ),
)

TABLES: tuple[Table, ...] = (
    DIGITAL_TRANSMISSION_SETTINGS,
    CENTRAL_NUMBER_TABLE,
    REMOTE_QUERY_NUMBERS,
    REPORT_ALARM_EVENTS,
    REPORT_RESTORE_EVENTS,
    IP_TRANSMISSION,
)
