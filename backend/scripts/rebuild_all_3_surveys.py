#!/usr/bin/env python3
"""
Reconstruye y activa en ls-test.c3.unam.mx los 3 formularios oficiales de ESPORA
con formato uniforme (fruity_twentythree), sliders horizontales 1-10, horarios
dinámicos por sede (subquestion relevance desde el Excel oficial), contacto de
emergencia compacto en una sola pregunta, opción 'No sé' en riesgo, mensaje final
general con Aviso de Privacidad, y lógica condicional/obligatoriedad auditada:

  - 118334: Encuesta de Primer Contacto - ESPORA
  - 228334: Información Complementaria de Inicio - ESPORA
  - 338334: Formato de Egreso y Satisfacción (CRES-4) - ESPORA
"""

import base64
import os
import sys
import httpx

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from config import settings
from scripts.update_survey_118334 import ENTITIES, DAYS, FRANJAS, build_relevance_for_slot

RPC_URL = settings.limesurvey_rpc_url
USERNAME = settings.limesurvey_username
PASSWORD = settings.limesurvey_password

SID_PRIMER_CONTACTO = 118334
SID_INICIO = 228334
SID_EGRESO = 338334

ESPORA_LOGO_URL = "https://raw.githubusercontent.com/sleepydog-21/ESPORA/main/frontend/assets/espora_logo.png"
LOGO_BANNER_HTML = (
    '<div style="text-align:center;margin-bottom:18px;padding-bottom:12px;border-bottom:3px solid #00A5B8;">'
    f'<img src="{ESPORA_LOGO_URL}" alt="ESPORA Psicológica" style="max-height:86px;width:auto;" />'
    '</div>'
)
LOGO_COMPACT_HTML = (
    '<div style="text-align:center;margin-bottom:10px;">'
    f'<img src="{ESPORA_LOGO_URL}" alt="ESPORA Psicológica" style="max-height:56px;width:auto;" />'
    '</div>'
)


def rpc_call(method: str, params: list):
    res = httpx.post(
        RPC_URL,
        json={"method": method, "params": params, "id": 1},
        timeout=30,
        verify=False,
    )
    res.raise_for_status()
    data = res.json()
    if data.get("error"):
        raise RuntimeError(f"RPC Error ({method}): {data['error']}")
    return data.get("result")


def build_question_lsq(
    sid: int,
    gid: int,
    title: str,
    qtype: str,
    question_text: str,
    mandatory: str = "Y",
    order: int = 1,
    relevance: str = "1",
    help_text: str = "",
    answers: list = None,
    subquestions: list = None,
    attributes: dict = None,
) -> str:
    """
    Construye XML .lsq válido para LimeSurvey (DBVersion 623).
    subquestions: lista de tuplas (code, text) o (code, text, sq_relevance)
    answers: lista de tuplas (code, text)
    attributes: dict {attribute_name: value} para <question_attributes>
    """
    subq_block = ""
    l10n_extra = ""
    next_l10n_id = 2

    if subquestions:
        sq_rows = []
        for idx, sq in enumerate(subquestions, start=1):
            sq_code = sq[0]
            sq_text = sq[1]
            sq_rel = sq[2] if len(sq) >= 3 else "1"
            sq_qid = 9100 + idx
            sq_rows.append(
                f"""   <row>
    <qid><![CDATA[{sq_qid}]]></qid>
    <parent_qid><![CDATA[9001]]></parent_qid>
    <sid><![CDATA[{sid}]]></sid>
    <gid><![CDATA[{gid}]]></gid>
    <type><![CDATA[T]]></type>
    <title><![CDATA[{sq_code}]]></title>
    <other><![CDATA[N]]></other>
    <question_order><![CDATA[{idx}]]></question_order>
    <scale_id><![CDATA[0]]></scale_id>
    <same_default><![CDATA[0]]></same_default>
    <relevance><![CDATA[{sq_rel}]]></relevance>
   </row>"""
            )
            l10n_extra += (
                f"""   <row>
    <id><![CDATA[{next_l10n_id}]]></id>
    <qid><![CDATA[{sq_qid}]]></qid>
    <question><![CDATA[{sq_text}]]></question>
    <help/>
    <language><![CDATA[es-MX]]></language>
   </row>\n"""
            )
            next_l10n_id += 1

        subq_block = f""" <subquestions>
  <fields>
   <fieldname>qid</fieldname>
   <fieldname>parent_qid</fieldname>
   <fieldname>sid</fieldname>
   <fieldname>gid</fieldname>
   <fieldname>type</fieldname>
   <fieldname>title</fieldname>
   <fieldname>other</fieldname>
   <fieldname>question_order</fieldname>
   <fieldname>scale_id</fieldname>
   <fieldname>same_default</fieldname>
   <fieldname>relevance</fieldname>
  </fields>
  <rows>
{chr(10).join(sq_rows)}
  </rows>
 </subquestions>"""

    ans_block = ""
    if answers:
        ans_rows = []
        ans_l10n_rows = []
        for idx, (a_code, a_text) in enumerate(answers, start=1):
            aid = 8100 + idx
            ans_rows.append(
                f"""   <row>
    <aid><![CDATA[{aid}]]></aid>
    <qid><![CDATA[9001]]></qid>
    <code><![CDATA[{a_code}]]></code>
    <sortorder><![CDATA[{idx}]]></sortorder>
    <assessment_value><![CDATA[0]]></assessment_value>
    <scale_id><![CDATA[0]]></scale_id>
   </row>"""
            )
            ans_l10n_rows.append(
                f"""   <row>
    <id><![CDATA[{idx}]]></id>
    <aid><![CDATA[{aid}]]></aid>
    <answer><![CDATA[{a_text}]]></answer>
    <language><![CDATA[es-MX]]></language>
   </row>"""
            )
        ans_block = f""" <answers>
  <fields>
   <fieldname>aid</fieldname>
   <fieldname>qid</fieldname>
   <fieldname>code</fieldname>
   <fieldname>sortorder</fieldname>
   <fieldname>assessment_value</fieldname>
   <fieldname>scale_id</fieldname>
  </fields>
  <rows>
{chr(10).join(ans_rows)}
  </rows>
 </answers>
 <answer_l10ns>
  <fields>
   <fieldname>id</fieldname>
   <fieldname>aid</fieldname>
   <fieldname>answer</fieldname>
   <fieldname>language</fieldname>
  </fields>
  <rows>
{chr(10).join(ans_l10n_rows)}
  </rows>
 </answer_l10ns>"""

    attr_block = ""
    if attributes:
        attr_rows = []
        for k, v in attributes.items():
            attr_rows.append(
                f"""   <row>
    <qid><![CDATA[9001]]></qid>
    <attribute><![CDATA[{k}]]></attribute>
    <value><![CDATA[{v}]]></value>
    <language/>
   </row>"""
            )
        attr_block = f""" <question_attributes>
  <fields>
   <fieldname>qid</fieldname>
   <fieldname>attribute</fieldname>
   <fieldname>value</fieldname>
   <fieldname>language</fieldname>
  </fields>
  <rows>
{chr(10).join(attr_rows)}
  </rows>
 </question_attributes>"""

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<document>
 <LimeSurveyDocType>Question</LimeSurveyDocType>
 <DBVersion>623</DBVersion>
 <languages>
  <language>es-MX</language>
 </languages>
 <questions>
  <fields>
   <fieldname>qid</fieldname>
   <fieldname>parent_qid</fieldname>
   <fieldname>sid</fieldname>
   <fieldname>gid</fieldname>
   <fieldname>type</fieldname>
   <fieldname>title</fieldname>
   <fieldname>preg</fieldname>
   <fieldname>other</fieldname>
   <fieldname>mandatory</fieldname>
   <fieldname>question_order</fieldname>
   <fieldname>scale_id</fieldname>
   <fieldname>same_default</fieldname>
   <fieldname>relevance</fieldname>
   <fieldname>modulename</fieldname>
  </fields>
  <rows>
   <row>
    <qid><![CDATA[9001]]></qid>
    <parent_qid><![CDATA[0]]></parent_qid>
    <sid><![CDATA[{sid}]]></sid>
    <gid><![CDATA[{gid}]]></gid>
    <type><![CDATA[{qtype}]]></type>
    <title><![CDATA[{title}]]></title>
    <preg/>
    <other><![CDATA[N]]></other>
    <mandatory><![CDATA[{mandatory}]]></mandatory>
    <question_order><![CDATA[{order}]]></question_order>
    <scale_id><![CDATA[0]]></scale_id>
    <same_default><![CDATA[0]]></same_default>
    <relevance><![CDATA[{relevance}]]></relevance>
    <modulename/>
   </row>
  </rows>
 </questions>
{subq_block}
{ans_block}
{attr_block}
 <question_l10ns>
  <fields>
   <fieldname>id</fieldname>
   <fieldname>qid</fieldname>
   <fieldname>question</fieldname>
   <fieldname>help</fieldname>
   <fieldname>language</fieldname>
  </fields>
  <rows>
   <row>
    <id><![CDATA[1]]></id>
    <qid><![CDATA[9001]]></qid>
    <question><![CDATA[{question_text}]]></question>
    <help><![CDATA[{help_text}]]></help>
    <language><![CDATA[es-MX]]></language>
   </row>
{l10n_extra}  </rows>
 </question_l10ns>
</document>"""


def import_q(skey: str, sid: int, gid: int, **kwargs):
    xml_str = build_question_lsq(sid=sid, gid=gid, **kwargs)
    b64_data = base64.b64encode(xml_str.encode("utf-8")).decode("ascii")
    return rpc_call("import_question", [skey, sid, gid, b64_data, "lsq", "N", kwargs["title"]])


def import_slider_1_10(skey: str, sid: int, gid: int, title: str, question_text: str, order: int,
                       left_label: str = "1 (Muy bajo)", right_label: str = "10 (Muy alto)", mandatory: str = "Y"):
    """Importa una pregunta numérica 1-10 compacta como Slider horizontal."""
    return import_q(
        skey,
        sid,
        gid,
        title=title,
        qtype="K",
        order=order,
        mandatory=mandatory,
        question_text=question_text,
        help_text="Desliza la barra para elegir un valor del 1 al 10.",
        subquestions=[("SQ001", f"{left_label}|{right_label}")],
        attributes={
            "slider_layout": "1",
            "slider_min": "1",
            "slider_max": "10",
            "slider_accuracy": "1",
            "slider_showminmax": "1",
            "slider_handle": "1",
            "slider_default_set": "0",
            "slider_middlestart": "0",
            "slider_separator": "|",
        },
    )


def apply_uniform_survey_style(skey: str, sid: int, welcome_html: str, end_html: str):
    rpc_call(
        "set_survey_properties",
        [
            skey,
            sid,
            {
                "template": "fruity_twentythree",
                "format": "G",
                "showprogress": "Y",
                "showwelcome": "Y",
                "showqnumcode": "X",
                "allowprev": "Y",
            },
        ],
    )
    rpc_call(
        "set_language_properties",
        [
            skey,
            sid,
            {
                "surveyls_welcometext": welcome_html,
                "surveyls_endtext": end_html,
            },
            "es-MX",
        ],
    )


def build_entity_schedule_expression() -> str:
    expr = '""'
    for e in reversed(ENTITIES):
        esc_text = f"{e['name']}: {e['schedule_text']}".replace('"', "'")
        expr = f'if(entidad.NAOK == "{e["code"]}", "{esc_text}", {expr})'
    return "{" + expr + "}"


def rebuild_all():
    skey = rpc_call("get_session_key", [USERNAME, PASSWORD])
    try:
        existing = rpc_call("list_surveys", [skey, USERNAME])
        existing_sids = {int(s["sid"]) for s in existing} if isinstance(existing, list) else set()

        for sid in [SID_PRIMER_CONTACTO, SID_INICIO, SID_EGRESO]:
            if sid in existing_sids:
                print(f"Eliminando versión anterior de encuesta {sid} para reconstruirla limpia...")
                rpc_call("delete_survey", [skey, sid])

        # =====================================================================
        # 1. PRIMER CONTACTO (SID 118334)
        # =====================================================================
        sid1 = int(rpc_call("add_survey", [skey, SID_PRIMER_CONTACTO, "Encuesta de Primer Contacto - ESPORA", "es-MX", "G"]))
        gid1_a = int(rpc_call("add_group", [skey, sid1, "Datos de Identificación y Disponibilidad", LOGO_COMPACT_HTML + "<p>Completa tus datos de contacto y elige tu entidad académica para ver los horarios disponibles en tu sede.</p>"]))
        gid1_b = int(rpc_call("add_group", [skey, sid1, "Motivo de Consulta y Valoración Inicial", LOGO_COMPACT_HTML + "<p>Esta información es confidencial y nos ayuda a canalizarte adecuadamente.</p>"]))

        import_q(skey, sid1, gid1_a, title="Nombre", qtype="S", order=1, mandatory="Y",
                 question_text="Nombre completo")
        import_q(skey, sid1, gid1_a, title="cuenta", qtype="S", order=2, mandatory="Y",
                 question_text="Número de cuenta UNAM")
        import_q(skey, sid1, gid1_a, title="correo", qtype="S", order=3, mandatory="Y",
                 question_text="Correo electrónico")
        import_q(skey, sid1, gid1_a, title="telefono", qtype="S", order=4, mandatory="Y",
                 question_text="Número de teléfono celular")

        # Contacto de emergencia compacto (una sola pregunta tipo Q con campos cortos)
        import_q(
            skey, sid1, gid1_a, title="contacto", qtype="Q", order=5, mandatory="Y",
            question_text="Datos de contacto de emergencia",
            help_text="Ingresa el nombre, parentesco, teléfono y correo electrónico de una persona de confianza.",
            subquestions=[
                ("NOM", "Nombre completo"),
                ("PAR", "Parentesco"),
                ("TEL", "Teléfono de emergencia"),
                ("COR", "Correo electrónico de contacto"),
            ],
            attributes={"text_input_width": "6", "label_input_columns": "4"},
        )

        # Entidad académica (32 sedes oficiales, incluye A32 Facultad de Odontología)
        entity_answers = [(e["code"], e["name"]) for e in ENTITIES]
        import_q(
            skey, sid1, gid1_a, title="entidad", qtype="!", order=6, mandatory="Y",
            question_text="¿En qué Entidad académica (Facultad, Escuela, Plantel ENP/CCH, Instituto o Centro) realizas tus estudios?",
            answers=entity_answers,
        )

        # Horarios dinámicos: SOLO muestra los días y franjas disponibles para la sede elegida
        slot_subquestions = []
        for d_code, d_name in DAYS:
            for f_code, f_label in FRANJAS:
                rel = build_relevance_for_slot(d_code, f_code)
                if rel != "0":
                    slot_subquestions.append((f"{f_code}_{d_code}", f"{d_name} — {f_label}", rel))

        sched_expr = build_entity_schedule_expression()
        import_q(
            skey, sid1, gid1_a, title="horarios", qtype="M", order=7, mandatory="Y",
            relevance="!is_empty(entidad.NAOK)",
            question_text=(
                "<p><strong>¿En qué días y horarios disponibles de tu sede puedes asistir a tus sesiones?</strong></p>"
                f"<p style='color:#00A5B8;font-size:0.95em;'><em>Horario oficial de atención en tu sede: {sched_expr}</em></p>"
            ),
            help_text="Solo se muestran los días y franjas en los que atiende tu entidad académica. Marca todas las opciones en las que tengas disponibilidad.",
            subquestions=slot_subquestions,
            attributes={"display_columns": "3"},
        )

        # Grupo 2: Motivo, sentimiento y riesgo con opción "No sé"
        import_q(
            skey, sid1, gid1_b, title="motivo", qtype="T", order=1, mandatory="Y",
            question_text="Motivo por el cual solicitas el servicio (por favor sé detallado/a)",
            attributes={"display_rows": "4"},
        )
        import_q(
            skey, sid1, gid1_b, title="sentimiento", qtype="L", order=2, mandatory="Y",
            question_text="¿Cómo te sientes actualmente?",
            answers=[
                ("A1", "Muy mal"),
                ("A2", "Mal"),
                ("A3", "Regular"),
                ("A4", "Bien"),
                ("A5", "Muy bien"),
            ],
            attributes={"display_columns": "1"},
        )
        import_q(
            skey, sid1, gid1_b, title="riesgo", qtype="L", order=3, mandatory="Y",
            question_text="¿Sientes que puedes estar actualmente en una situación de riesgo?",
            answers=[
                ("SI", "Sí"),
                ("NO", "No"),
                ("NS", "No sé"),
            ],
        )
        import_q(
            skey, sid1, gid1_b, title="actualmente", qtype="T", order=4, mandatory="N",
            relevance='riesgo.NAOK == "SI" or riesgo.NAOK == "NS"',
            question_text="Si lo deseas, explícanos brevemente en qué situación de riesgo te sientes (opcional)",
            attributes={"display_rows": "3"},
        )
        import_q(
            skey, sid1, gid1_b, title="discapacidadsn", qtype="L", order=5, mandatory="Y",
            question_text="¿Te identificas como una persona con discapacidad o vives con alguna condición de salud permanente?",
            answers=[
                ("SI", "Sí"),
                ("NO", "No"),
            ],
        )
        import_q(
            skey, sid1, gid1_b, title="discapacidadcual", qtype="S", order=6, mandatory="N",
            relevance='discapacidadsn.NAOK == "SI"',
            question_text="En caso afirmativo, indícanos cuál (discapacidad o condición de salud permanente):",
        )

        welcome_1 = (
            LOGO_BANNER_HTML +
            "<p>Bienvenido/a al formulario de <strong>Primer Contacto del Programa ESPORA Psicológica - UNAM</strong>.</p>"
            "<p>Tus datos son estrictamente confidenciales. Al concluir tu registro quedarás integrado/a en la lista de atención de tu entidad académica.</p>"
        )
        end_1 = (
            LOGO_BANNER_HTML +
            "<p><strong>¡Muchas gracias por registrarte en ESPORA Psicológica!</strong></p>"
            "<p>Hemos recibido tu solicitud correctamente. Cuando se asigne tu espacio, una o un psicoterapeuta de tu sede se pondrá en contacto contigo por correo electrónico para acordar el día y la hora de tu primera sesión (te recomendamos revisar también tu carpeta de correo no deseado/spam).</p>"
            "<p>Puedes consultar nuestro <strong>Aviso de Privacidad</strong> en: "
            '<a href="http://www.espora.unam.mx/aviso.html" target="_blank" rel="noreferrer noopener">http://www.espora.unam.mx/aviso.html</a></p>'
        )
        apply_uniform_survey_style(skey, sid1, welcome_1, end_1)
        print("✅ 118334 activada:", rpc_call("activate_survey", [skey, sid1]))

        # =====================================================================
        # 2. INFORMACIÓN COMPLEMENTARIA DE INICIO (SID 228334)
        # =====================================================================
        sid2 = int(rpc_call("add_survey", [skey, SID_INICIO, "Información Complementaria de Inicio - ESPORA", "es-MX", "G"]))
        gid2 = int(rpc_call("add_group", [skey, sid2, "Datos Académicos y Antecedentes Clínicos", LOGO_COMPACT_HTML + "<p>Por favor completa los siguientes datos para tu expediente clínico en el Programa ESPORA.</p>"]))

        import_q(skey, sid2, gid2, title="folio", qtype="S", order=1, mandatory="N",
                 question_text="Folio de registro ESPORA o Número de cuenta UNAM",
                 help_text="Si entraste desde el enlace enviado a tu correo, confirma tu número de cuenta o folio.")
        import_q(skey, sid2, gid2, title="curp", qtype="S", order=2, mandatory="Y",
                 question_text="CURP",
                 help_text="Ingresa tu Clave Única de Registro de Población (18 caracteres).",
                 attributes={"maximum_chars": "18"})
        import_q(skey, sid2, gid2, title="edad", qtype="N", order=3, mandatory="N",
                 question_text="Edad (años cumplidos)")
        estados_mx = [
            ("AGS", "Aguascalientes"), ("BC", "Baja California"), ("BCS", "Baja California Sur"),
            ("CAM", "Campeche"), ("CHIS", "Chiapas"), ("CHIH", "Chihuahua"),
            ("CDMX", "Ciudad de México"), ("COAH", "Coahuila"), ("COL", "Colima"),
            ("DGO", "Durango"), ("EDOMEX", "Estado de México"), ("GTO", "Guanajuato"),
            ("GRO", "Guerrero"), ("HGO", "Hidalgo"), ("JAL", "Jalisco"),
            ("MICH", "Michoacán"), ("MOR", "Morelos"), ("NAY", "Nayarit"),
            ("NL", "Nuevo León"), ("OAX", "Oaxaca"), ("PUE", "Puebla"),
            ("QRO", "Querétaro"), ("QROO", "Quintana Roo"), ("SLP", "San Luis Potosí"),
            ("SIN", "Sinaloa"), ("SON", "Sonora"), ("TAB", "Tabasco"),
            ("TAM", "Tamaulipas"), ("TLAX", "Tlaxcala"), ("VER", "Veracruz"),
            ("YUC", "Yucatán"), ("ZAC", "Zacatecas"), ("EXT", "Otro país / Extranjero"),
        ]
        import_q(skey, sid2, gid2, title="estado", qtype="!", order=4, mandatory="Y",
                 question_text="¿De qué estado eres originario/a o resides actualmente?",
                 answers=estados_mx)
        import_q(skey, sid2, gid2, title="genero", qtype="L", order=5, mandatory="Y",
                 question_text="¿Con qué género te identificas?",
                 answers=[
                     ("HOM", "Hombre"),
                     ("MUJ", "Mujer"),
                     ("NB", "No binario"),
                     ("HT", "Hombre trans"),
                     ("MT", "Mujer trans"),
                     ("GF", "Género fluido"),
                     ("PND", "Prefiero no decir"),
                 ],
                 attributes={"display_columns": "2"})
        import_q(skey, sid2, gid2, title="cicloingreso", qtype="S", order=6, mandatory="Y",
                 question_text="Ciclo escolar de ingreso al nivel de estudios en el que te encuentras actualmente",
                 help_text="Ejemplo: 2024-1")
        import_q(skey, sid2, gid2, title="semestreactual", qtype="S", order=7, mandatory="Y",
                 question_text="Año o semestre que cursas actualmente")
        import_q(skey, sid2, gid2, title="materiasadeuda", qtype="N", order=8, mandatory="Y",
                 question_text="Número de materias adeudadas (coloca 0 si no adeudas ninguna)")
        import_q(skey, sid2, gid2, title="discapacidadsn", qtype="L", order=9, mandatory="Y",
                 question_text="¿Vives con alguna discapacidad?",
                 answers=[("SI", "Sí"), ("NO", "No")])
        import_q(skey, sid2, gid2, title="discapacidad", qtype="S", order=10, mandatory="N",
                 relevance='discapacidadsn.NAOK == "SI"',
                 question_text="En caso afirmativo, ¿cuál discapacidad? (opcional)")
        import_q(skey, sid2, gid2, title="atencionpsico", qtype="L", order=11, mandatory="Y",
                 question_text="¿Anteriormente habías asistido a algún espacio de atención psicológica?",
                 answers=[("SI", "Sí"), ("NO", "No")])
        import_q(skey, sid2, gid2, title="atencionpsiq", qtype="L", order=12, mandatory="Y",
                 question_text="¿Anteriormente habías asistido a atención psiquiátrica?",
                 answers=[("SI", "Sí"), ("NO", "No")])
        import_q(
            skey, sid2, gid2, title="areasafectadas", qtype="M", order=13, mandatory="Y",
            question_text="¿Cuáles de las siguientes áreas se han visto afectadas en tu vida en relación con tu motivo de consulta?",
            subquestions=[
                ("ESC", "Escolar"), ("FAM", "Familiar"), ("SOC", "Social"),
                ("LAB", "Laboral"), ("PAR", "Pareja"), ("SEX", "Sexual"),
                ("EMO", "Emocional"), ("OTR", "Otra"),
            ],
            attributes={"display_columns": "2"},
        )
        import_slider_1_10(
            skey, sid2, gid2, title="malestar110", order=14,
            question_text="Del 1 al 10, ¿cómo te sientes actualmente?",
            left_label="1 (Muy mal)", right_label="10 (Muy bien)",
        )
        import_q(
            skey, sid2, gid2, title="tiempomalestar", qtype="L", order=15, mandatory="Y",
            question_text="¿Desde cuándo empezaste a sentir el malestar actual?",
            answers=[
                ("T1", "Hace 2 semanas"), ("T2", "Hace 1 mes"), ("T3", "Hace 3 meses"),
                ("T4", "Hace 6 meses"), ("T5", "Hace 1 año"), ("T6", "Hace 2 años"),
                ("T7", "Hace 3 años"), ("T8", "Hace más de 3 años"),
            ],
            attributes={"display_columns": "2"},
        )

        welcome_2 = LOGO_BANNER_HTML + "<p>Este cuestionario breve complementa tu expediente clínico de inicio en <strong>ESPORA Psicológica - UNAM</strong>. Toma menos de 5 minutos.</p>"
        end_2 = (
            LOGO_BANNER_HTML +
            "<p><strong>¡Muchas gracias por completar tu cuestionario de inicio!</strong></p>"
            "<p>Tu información ya quedó registrada de forma confidencial en tu expediente clínico.</p>"
            '<p>Aviso de Privacidad: <a href="http://www.espora.unam.mx/aviso.html" target="_blank" rel="noreferrer noopener">http://www.espora.unam.mx/aviso.html</a></p>'
        )
        apply_uniform_survey_style(skey, sid2, welcome_2, end_2)
        print("✅ 228334 activada:", rpc_call("activate_survey", [skey, sid2]))

        # =====================================================================
        # 3. FORMATO DE EGRESO Y SATISFACCIÓN CRES-4 (SID 338334)
        # =====================================================================
        sid3 = int(rpc_call("add_survey", [skey, SID_EGRESO, "Formato de Egreso y Satisfacción (CRES-4) - ESPORA", "es-MX", "G"]))
        gid3_a = int(rpc_call("add_group", [skey, sid3, "Evaluación de tu Proceso en ESPORA", LOGO_COMPACT_HTML + "<p>Queremos conocer tu opinión sobre el Programa ESPORA y sobre la atención que recibiste para seguir mejorando.</p>"]))
        gid3_b = int(rpc_call("add_group", [skey, sid3, "Escala de Satisfacción con el Tratamiento (CRES-4)", LOGO_COMPACT_HTML + "<p>Finalmente, cuatro preguntas breves para evaluar nuestros resultados como programa.</p>"]))

        import_q(skey, sid3, gid3_a, title="folio", qtype="S", order=1, mandatory="N",
                 question_text="Folio de registro ESPORA o Número de cuenta UNAM")
        import_q(skey, sid3, gid3_a, title="motivobreve", qtype="S", order=2, mandatory="Y",
                 question_text="1. Brevemente, ¿cuál fue tu motivo de consulta?",
                 help_text="Máximo 100 caracteres.")
        import_q(
            skey, sid3, gid3_a, title="areasmejoria", qtype="M", order=3, mandatory="Y",
            question_text="2. ¿Cuáles son las áreas en las que notaste una mejoría?",
            subquestions=[
                ("A1", "Escolar"), ("A2", "Familiar"), ("A3", "Social"),
                ("A4", "Laboral"), ("A5", "Pareja"), ("A6", "Sexual"),
                ("A7", "Emocional"), ("A8", "Otra"), ("A9", "Ninguna"),
            ],
            attributes={"display_columns": "3"},
        )
        import_slider_1_10(
            skey, sid3, gid3_a, title="califatencion", order=4,
            question_text="3. En una escala del 1 al 10, ¿cómo calificarías la atención recibida?",
            left_label="1 (Muy mala)", right_label="10 (Excelente)",
        )
        import_q(
            skey, sid3, gid3_a, title="califporque", qtype="T", order=5, mandatory="N",
            relevance="!is_empty(califatencion_SQ001.NAOK) and califatencion_SQ001.NAOK <= 8",
            question_text="3b. ¿Por qué calificaste con 8 o menos la atención recibida? (opcional)",
            attributes={"display_rows": "3"},
        )
        import_slider_1_10(
            skey, sid3, gid3_a, title="probrecomendar", order=6,
            question_text="4. En una escala del 1 al 10, ¿qué tan probable es que recomiendes ESPORA a un amigo/a o compañero/a?",
            left_label="1 (Nada probable)", right_label="10 (Muy probable)",
        )
        import_q(
            skey, sid3, gid3_a, title="recomporque", qtype="T", order=7, mandatory="N",
            relevance="!is_empty(probrecomendar_SQ001.NAOK) and probrecomendar_SQ001.NAOK <= 8",
            question_text="4b. ¿Por qué asignaste 8 o menos en tu probabilidad de recomendar ESPORA? (opcional)",
            attributes={"display_rows": "3"},
        )
        import_slider_1_10(skey, sid3, gid3_a, title="p5estadoactual", order=8,
                           question_text="5. Del 1 al 10, ¿cómo te sientes actualmente?",
                           left_label="1 (Muy mal)", right_label="10 (Muy bien)")
        import_slider_1_10(skey, sid3, gid3_a, title="p6comprension", order=9,
                           question_text="6. Del 1 al 10, ¿qué tanto te ayudó el proceso a comprender de dónde proviene tu malestar?",
                           left_label="1 (Nada)", right_label="10 (Muchísimo)")
        import_slider_1_10(skey, sid3, gid3_a, title="p7cambios", order=10,
                           question_text="7. Del 1 al 10, ¿qué tanto sientes que hubo cambios dentro de ti después del tratamiento?",
                           left_label="1 (Nada)", right_label="10 (Muchísimo)")
        import_slider_1_10(skey, sid3, gid3_a, title="p8alivio", order=11,
                           question_text="8. Del 1 al 10, ¿qué tanto te generó alivio emocional el hablar en las sesiones?",
                           left_label="1 (Nada)", right_label="10 (Muchísimo)")
        import_slider_1_10(skey, sid3, gid3_a, title="p9decisiones", order=12,
                           question_text="9. Del 1 al 10, ¿qué tanto te ayudó el proceso a tomar decisiones para estar mejor?",
                           left_label="1 (Nada)", right_label="10 (Muchísimo)")
        import_slider_1_10(skey, sid3, gid3_a, title="p10escuchado", order=13,
                           question_text="10. Del 1 al 10, ¿qué tan escuchado/a te sentiste en las sesiones?",
                           left_label="1 (Nada)", right_label="10 (Muchísimo)")
        import_slider_1_10(skey, sid3, gid3_a, title="p11espacioseg", order=14,
                           question_text="11. Del 1 al 10, ¿qué tanto sentiste que en este espacio puedes hablar de cosas que no puedes decir en otros lugares de tu entorno?",
                           left_label="1 (Nada)", right_label="10 (Muchísimo)")

        # Grupo 2: Escala CRES-4
        import_q(
            skey, sid3, gid3_b, title="cres1satisfac", qtype="L", order=1, mandatory="Y",
            question_text="1. En general, ¿qué tan satisfecho/a estás con la forma en la que tu terapeuta ha tratado el problema por el que pediste la atención?",
            answers=[
                ("0", "Completamente insatisfecho/a (0)"),
                ("1", "Muy insatisfecho/a (1)"),
                ("2", "Algo insatisfecho/a (2)"),
                ("3", "Bastante satisfecho/a (3)"),
                ("4", "Muy satisfecho/a (4)"),
                ("5", "Completamente satisfecho/a (5)"),
            ],
        )
        import_q(
            skey, sid3, gid3_b, title="cres2ayuda", qtype="L", order=2, mandatory="Y",
            question_text="2. ¿En qué medida te ha ayudado el tratamiento en relación al problema específico que te llevó a pedir la atención?",
            answers=[
                ("A", "No estoy seguro/a"),
                ("B", "Hizo que las cosas empeoraran bastante"),
                ("C", "Hizo que las cosas empeoraran un poco"),
                ("D", "No ha habido cambios"),
                ("E", "Hizo que las cosas mejoraran algo"),
                ("F", "Hizo que las cosas mejoraran mucho"),
            ],
        )
        import_q(
            skey, sid3, gid3_b, title="cres3emoinicio", qtype="L", order=3, mandatory="Y",
            question_text="3. ¿Cuál era tu estado emocional general cuando empezó el tratamiento?",
            answers=[
                ("A", "Estaba muy mal, apenas lograba hacer frente a las cosas"),
                ("B", "Estaba bastante mal, la vida me resultaba a menudo muy dura"),
                ("C", "Regular, tenía mis altibajos"),
                ("D", "Estaba bastante bien, no tenía problemas graves"),
                ("E", "Estaba muy bien, me gustaba mucho la vida que llevaba"),
            ],
        )
        import_q(
            skey, sid3, gid3_b, title="cres4emoactual", qtype="L", order=4, mandatory="Y",
            question_text="4. ¿Cuál es tu estado emocional en este momento?",
            answers=[
                ("A", "Estoy muy mal, apenas logro hacer frente a las cosas"),
                ("B", "Estoy bastante mal, la vida es por lo general muy dura para mí"),
                ("C", "Regular, tengo mis altibajos"),
                ("D", "Estoy bastante bien, no tengo problemas graves"),
                ("E", "Estoy muy bien, me gusta mucho la vida que llevo"),
            ],
        )

        welcome_3 = LOGO_BANNER_HTML + "<p>¡Hola! Gracias por haber sido parte del <strong>Programa ESPORA Psicológica - UNAM</strong>. Tus respuestas en este cuestionario de egreso son confidenciales y nos ayudan a mejorar el servicio.</p>"
        end_3 = (
            LOGO_BANNER_HTML +
            "<p><strong>¡Muchas gracias por compartir tu experiencia con ESPORA!</strong></p>"
            "<p>Tus respuestas fueron registradas correctamente.</p>"
            '<p>Aviso de Privacidad: <a href="http://www.espora.unam.mx/aviso.html" target="_blank" rel="noreferrer noopener">http://www.espora.unam.mx/aviso.html</a></p>'
        )
        apply_uniform_survey_style(skey, sid3, welcome_3, end_3)
        print("✅ 338334 activada:", rpc_call("activate_survey", [skey, sid3]))

    finally:
        rpc_call("release_session_key", [skey])


if __name__ == "__main__":
    rebuild_all()
