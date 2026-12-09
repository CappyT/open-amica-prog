"""SMS messages section: the text of the event messages and of the system data message.

Section `sms_messages` starts at 6516, 288 bytes: 8 event messages of 30 characters, then one
message of 48 characters. Text is Latin-1, ended by 0x00 or 0xFF and filled with 0xFF.
"""

from .communicator_codecs import param
from .model import Bits, Kind, Table

SECTION = "sms_messages"
BASE = 6516
EVENT_LEN = 30
EVENTS = 8
SYSTEM_LEN = 48

SMS_EVENT_MESSAGES = Table(
    key="sms_event_messages",
    section=SECTION,
    label_it="Messaggi evento fonia e SMS",
    plain_it="Testi dei messaggi degli eventi",
    label_en="Voice and SMS event messages",
    count=EVENTS,
    params=(
        param(
            "text",
            "Messaggio SMS",
            "Testo inviato quando succede l'evento",
            "SMS message",
            Kind.TEXT,
            lambda i: Bits(BASE + EVENT_LEN * i, size=EVENT_LEN),
        ),
    ),
)

SMS_SYSTEM_MESSAGE = Table(
    key="sms_system_message",
    section=SECTION,
    label_it="Dati impianto",
    plain_it="Testo dei dati dell'impianto",
    label_en="Installation data message",
    count=1,
    params=(
        param(
            "text",
            "Messaggio SMS dati impianto",
            "Testo che identifica l'impianto negli SMS di sistema",
            "Installation data message",
            Kind.TEXT,
            lambda _i: Bits(BASE + EVENT_LEN * EVENTS, size=SYSTEM_LEN),
        ),
    ),
)

TABLES: tuple[Table, ...] = (SMS_EVENT_MESSAGES, SMS_SYSTEM_MESSAGE)
