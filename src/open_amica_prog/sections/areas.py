"""Areas: the 8 areas of the zones section, with the flag byte stored in the zone_ex segment."""

from open_amica_prog.sections.model import Bits, Kind, Param, Table

AREAS = 8
FLAGS_ADDR = 2755
LABEL_ADDR = 5953
LABEL_SIZE = 16
QUICK_SMS_ADDR = 18401


def _flag(address: int):
    return lambda i: Bits(address, shift=i, width=1)


def _p(key, label_it, plain_it, label_en, kind, locate) -> Param:
    return Param(key, label_it, plain_it, label_en, kind, locate)


AREAS_TABLE = Table(
    key="areas",
    section="zones",
    label_it="Aree",
    plain_it="Aree",
    label_en="Areas",
    count=AREAS,
    params=(
        _p(
            "name",
            "Descrizione",
            "Nome dell'area",
            "Area description",
            Kind.TEXT,
            lambda i: Bits(LABEL_ADDR + LABEL_SIZE * i, size=LABEL_SIZE),
        ),
        _p(
            "quick_arming",
            "Inserimento rapido",
            "Inserimento rapido dell'area",
            "Quick arming",
            Kind.BOOL,
            _flag(FLAGS_ADDR),
        ),
        _p(
            "sms_on_arm",
            "Invio SMS Ins./Dis.",
            "SMS quando l'area cambia stato",
            "SMS on arm/disarm",
            Kind.BOOL,
            _flag(FLAGS_ADDR + 1),
        ),
        _p(
            "sms_quick_arming",
            "SMS inserimento rapido",
            "SMS dopo un inserimento rapido",
            "SMS on quick arming",
            Kind.BOOL,
            _flag(QUICK_SMS_ADDR),
        ),
    ),
)

TABLES: tuple[Table, ...] = (AREAS_TABLE,)
