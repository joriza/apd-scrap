"""Constantes y reglas de dominio puras (sin imports de apd_scrap)."""

from collections.abc import Iterable, Mapping
from datetime import date, datetime
from typing import Any

# Asignaturas autorizadas (lista del usuario, cambia ~1 vez al año).
# Fuente de verdad en código; se sincroniza a la tabla asignaturas_autorizadas.
ASIGNATURAS_AUTORIZADAS: tuple[str, ...] = (
    "*RA",
    "*TM",
    "+3Z",
    "+4I",
    "+5L",
    "+5O",
    "+6D",
    "-4I",
    "-8L",
    "-8O",
    "-Q3",
    "/HO",
    "/LA",
    "/MS",
    "/PA",
    "/RA",
    "/TM",
    "AAE",
    "AAG",
    "ADW",
    "APE",
    "BDD",
    "C3Z",
    "C4I",
    "CBP",
    "CDE",
    "CDL",
    "CDR",
    "CEN",
    "CMA",
    "CME",
    "CPR",
    "CUU",
    "CYA",
    "CZ3",
    "CZD",
    "CZZ",
    "DAC",
    "DPD",
    "DTA",
    "DTE",
    "DWD",
    "DWE",
    "EAL",
    "EAU",
    "ECP",
    "EEM",
    "EER",
    "EFF",
    "EIN",
    "ELD",
    "ELI",
    "EME",
    "EMI",
    "EMQ",
    "ENS",
    "ESQ",
    "EYE",
    "FCM",
    "FIS",
    "FQA",
    "GAD",
    "GER",
    "IAF",
    "IBT",
    "ICM",
    "IDA",
    "IE",
    "IEF",
    "IHA",
    "IHD",
    "IIM",
    "IMC",
    "IMO",
    "IMR",
    "IMU",
    "IND",
    "INM",
    "INS",
    "INT",
    "IOO",
    "IPP",
    "IRI",
    "ISC",
    "J3Z",
    "J4I",
    "JAM",
    "JBA",
    "JBP",
    "JCD",
    "JDL",
    "JFI",
    "JIC",
    "JIE",
    "JIF",
    "JJS",
    "JLM",
    "JLP",
    "JMA",
    "JOM",
    "JOS",
    "JPK",
    "JSP",
    "JUU",
    "JZD",
    "JZZ",
    "LAP",
    "LCC",
    "LDB",
    "LDW",
    "LEE",
    "LEI",
    "LHW",
    "LME",
    "LPR",
    "LRI",
    "LSO",
    "LT1",
    "LT2",
    "LTE",
    "LTR",
    "LTS",
    "MAE",
    "MAQ",
    "MCA",
    "MCC",
    "MCE",
    "MCI",
    "MDI",
    "MDS",
    "MEA",
    "MEE",
    "MEF",
    "MEM",
    "MEN",
    "MIN",
    "MIS",
    "MME",
    "MMO",
    "MMT",
    "MOE",
    "MOS",
    "MOX",
    "MQE",
    "MSE",
    "MTM",
    "MYA",
    "MYS",
    "NIA",
    "NIC",
    "NTI",
    "OFQ",
    "OI",
    "OIS",
    "OME",
    "OMM",
    "OPE",
    "OPM",
    "OTR",
    "OUG",
    "OYM",
    "OYV",
    "PCE",
    "PCS",
    "PCT",
    "PD4",
    "PD5",
    "PD6",
    "PDN",
    "PDS",
    "PIA",
    "PLI",
    "PMI",
    "PMO",
    "POO",
    "PPI",
    "PPQ",
    "PPR",
    "PPU",
    "PPV",
    "PQP",
    "PQT",
    "PRA",
    "PRM",
    "PRN",
    "PSR",
    "PT1",
    "PWD",
    "PYD",
    "PYR",
    "PYY",
    "REM",
    "RGG",
    "RMA",
    "RMO",
    "RPG",
    "SA",
    "SCT",
    "SD",
    "SEE",
    "SGA",
    "SHN",
    "SI",
    "SLE",
    "SM",
    "SP",
    "SS",
    "ST1",
    "ST2",
    "ST4",
    "STR",
    "STS",
    "TAM",
    "TAN",
    "TCN",
    "TCO",
    "TCT",
    "TDN",
    "TEM",
    "TER",
    "TET",
    "TGM",
    "TGS",
    "TIC",
    "TLI",
    "TLM",
    "TML",
    "TMT",
    "TQG",
    "TTM",
    "UYC",
    "VEN",
    "VMA",
    "WAS",
    "WIF",
    "WLA",
    "WMT",
    "WOP",
    "WPB",
    "WSL",
    "WTM",
    "WTR",
    "WUU",
    "YFF",
    "YLI",
    "YNM",
)


def clave_escuela(escuela: str) -> str:
    """Identidad de escuela para comparar solapes: últimas 6 letras.

    La API trae '0136DM0453' (código + sede); el código de escuela real
    es el sufijo (formato ActosPublicos). Cadenas cortas quedan iguales.
    """
    s = (escuela or "").strip()
    return s[-6:] if len(s) > 6 else s


# Estados que implican que la oferta ya no acepta postulantes: tras la
# pasada final se congelan y no se vuelven a consultar.
ESTADOS_CERRADOS: frozenset[str] = frozenset(
    {"CERRADA", "DESIGNADA", "DESIERTA", "FINALIZADA", "ANULADA", "RENUNCIADA"}
)


def esta_cerrada(estado: object) -> bool:
    """True si el estado de la oferta está en ESTADOS_CERRADOS (case-insensitive)."""
    return str(estado or "").upper() in ESTADOS_CERRADOS


def _aplica_rango(rango: dict[str, Any], fecha: date) -> bool:
    """True si la fecha cae dentro del rango (ambos extremos inclusive)."""
    desde = str(rango["desde"])
    hasta = str(rango["hasta"])
    if len(desde) == 10:
        d0 = date.fromisoformat(desde)
        d1 = date.fromisoformat(hasta)
        if d0 <= d1:
            return d0 <= fecha <= d1
        # envuelve fin de año (comparación con año): anclado al año de desde
        try:
            fin = date(d0.year + 1, d1.month, d1.day)
        except ValueError:  # 29/02 en año siguiente no bisiesto
            fin = date(d0.year + 1, d1.month, 28)
        return d0 <= fecha <= fin
    md = (fecha.month, fecha.day)
    m0 = (int(desde[:2]), int(desde[3:]))
    m1 = (int(hasta[:2]), int(hasta[3:]))
    if m0 <= m1:
        return m0 <= md <= m1
    # envuelve fin de año (recurrente): ej. 12-16 -> 02-09
    return md >= m0 or md <= m1


def vigente_en(rangos: Any, fecha: date | datetime) -> bool:
    """Semántica de vigencia S2 para una fecha (ambos extremos inclusive).

    - Sin rangos o lista vacía: siempre vigente.
    - Con al menos un `incluir`: ventana activa = unión de los `incluir`.
    - Sin `incluir`: base todo el año.
    - Los `excluir` restan de la ventana; en solape gana `excluir`.
    """
    if not rangos:
        return True
    if isinstance(fecha, datetime):
        fecha = fecha.date()
    incluir = [r for r in rangos if r.get("modo") == "incluir"]
    excluir = [r for r in rangos if r.get("modo") == "excluir"]
    activo = any(_aplica_rango(r, fecha) for r in incluir) if incluir else True
    if activo and any(_aplica_rango(r, fecha) for r in excluir):
        activo = False
    return activo


def iges_con_cambio_estado(
    previos: Mapping[int, str], docs: Iterable[Mapping[str, Any]]
) -> list[int]:
    """IGEs cuyo estado cambió respecto al snapshot previo (solo existentes)."""
    cambiados: set[int] = set()
    for doc in docs:
        ige = doc.get("ige")
        estado = doc.get("estado")
        if not ige or not estado:
            continue
        anterior = previos.get(int(ige))
        if anterior is not None and anterior != estado:
            cambiados.add(int(ige))
    return sorted(cambiados)
