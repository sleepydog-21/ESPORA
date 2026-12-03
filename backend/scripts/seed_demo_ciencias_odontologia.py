"""
Seed de datos de demostración para:
1. Facultad de Ciencias, UNAM (site_id=11): asegura coordinador + 2 terapeutas listos para demo en vivo.
2. Facultad de Odontología, UNAM (site_id=17): asegura coordinador + 2 terapeutas + 18 alumnos dummy
   en TODOS los niveles (Lista de Espera, Derivados API, Asignados, Activos con sesiones/citas,
   Finalizados y Cancelados) + feedback semanal de Clima de Terapeutas.

Idempotente: si los registros ya existen (por email o student_account), los actualiza sin duplicar.
"""
import sys
import os
from datetime import datetime, timedelta, date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database import SessionLocal
import models
import auth


def upsert_user(db, email, full_name, role, site_id, password="Espora2026!"):
    u = db.query(models.User).filter(models.User.email == email).first()
    if not u:
        u = models.User(
            email=email,
            hashed_password=auth.get_password_hash(password),
            role=role,
            site_id=site_id,
            full_name=full_name,
            is_active=True,
        )
        db.add(u)
        db.commit()
        db.refresh(u)
    else:
        u.full_name = full_name
        u.site_id = site_id
        u.is_active = True
        u.hashed_password = auth.get_password_hash(password)
        db.commit()
        db.refresh(u)
    return u


def main():
    db = SessionLocal()
    try:
        # 1. Localizar sedes oficiales
        site_ciencias = db.query(models.Site).filter(models.Site.name == "Facultad de Ciencias, UNAM").first()
        site_odonto = db.query(models.Site).filter(models.Site.name == "Facultad de Odontología, UNAM").first()
        if not site_ciencias or not site_odonto:
            print("ERROR: No se encontraron las sedes oficiales de Ciencias u Odontología.")
            return

        # 2. Asegurar cuentas de Ciencias (Site 11)
        coord_ci = upsert_user(db, "coord.ciencias@unam.mx", "Coordinación Facultad de Ciencias", models.RoleEnum.COORDINATOR, site_ciencias.id)
        th_ci_1 = upsert_user(db, "terapeuta.ciencias@espora.unam.mx", "Dra. Valeria Morales (Ciencias)", models.RoleEnum.THERAPIST, site_ciencias.id)
        th_ci_2 = upsert_user(db, "terapeuta2.ciencias@espora.unam.mx", "Mtro. Rodrigo Chávez (Ciencias)", models.RoleEnum.THERAPIST, site_ciencias.id)

        # 3. Asegurar cuentas de Odontología (Site 17)
        coord_od = upsert_user(db, "coord.odontologia@espora.unam.mx", "Coordinación Facultad de Odontología", models.RoleEnum.COORDINATOR, site_odonto.id)
        th_od_1 = upsert_user(db, "terapeuta.odontologia@espora.unam.mx", "Dra. Mariana Castellanos", models.RoleEnum.THERAPIST, site_odonto.id)
        th_od_2 = upsert_user(db, "terapeuta2.odontologia@espora.unam.mx", "Mtro. Alejandro Ibarra", models.RoleEnum.THERAPIST, site_odonto.id)

        now = datetime.utcnow()

        # 4. Alumnos dummy en TODOS los niveles para Facultad de Odontología (18 casos)
        dummy_students = [
            # --- LISTA DE ESPERA (6: incluye 2 rojo, 2 ámbar, 2 verde, 1 derivado de API) ---
            {
                "acc": "320001001", "name": "Camila Hernández Vega", "email": "camila.hernandez@odonto.unam.mx",
                "gender": "Femenino", "age": 20, "career": "Cirujano Dentista", "status": models.CaseStatusEnum.WAITING,
                "source": "api", "therapist": None, "weeks_ago": 0, "urgency": "Muy mal",
                "horario": "Lunes 09:00-12:00, Miércoles 09:00-12:00",
                "summary": "Derivado de API tras crisis de pánico en clínica. Refiere desesperanza y ansiedad intensa.",
                "api": True, "issues": ["ANSIEDAD", "DESESPERANZA"]
            },
            {
                "acc": "320001002", "name": "Mateo Ramírez Solís", "email": "mateo.ramirez@odonto.unam.mx",
                "gender": "Masculino", "age": 22, "career": "Cirujano Dentista", "status": models.CaseStatusEnum.WAITING,
                "source": "limesurvey", "therapist": None, "weeks_ago": 0, "urgency": "Muy mal",
                "horario": "Martes 14:00-18:00, Jueves 14:00-18:00",
                "summary": "Episodios fuertes de depresión, tristeza constante y pensamientos de autolesión por presión familiar.",
                "api": False, "issues": ["TRISTEZA", "AUTOLESIONES"]
            },
            {
                "acc": "320001003", "name": "Sofía Mendoza Cruz", "email": "sofia.mendoza@odonto.unam.mx",
                "gender": "Femenino", "age": 19, "career": "Cirujano Dentista", "status": models.CaseStatusEnum.WAITING,
                "source": "limesurvey", "therapist": None, "weeks_ago": 1, "urgency": "Mal",
                "horario": "Lunes 15:00-18:00, Viernes 10:00-13:00",
                "summary": "Siente mucha ansiedad antes de evaluaciones prácticas en clínica y dificultad para dormir.",
                "api": False, "issues": ["ANSIEDAD", "PROBLEMAS ACADÉMICOS"]
            },
            {
                "acc": "320001004", "name": "Diego López Nava", "email": "diego.lopez@odonto.unam.mx",
                "gender": "Masculino", "age": 21, "career": "Cirujano Dentista", "status": models.CaseStatusEnum.WAITING,
                "source": "limesurvey", "therapist": None, "weeks_ago": 1, "urgency": "Regular",
                "horario": "Miércoles 12:00-15:00, Jueves 12:00-15:00",
                "summary": "Proceso de duelo reciente por pérdida de abuelo materno; busca acompañamiento emocional.",
                "api": False, "issues": ["PÉRDIDAS / DUELOS"]
            },
            {
                "acc": "320001005", "name": "Valentina Torres Ríos", "email": "valentina.torres@odonto.unam.mx",
                "gender": "Femenino", "age": 20, "career": "Cirujano Dentista", "status": models.CaseStatusEnum.WAITING,
                "source": "limesurvey", "therapist": None, "weeks_ago": 2, "urgency": "Regular",
                "horario": "Martes 09:00-12:00, Viernes 09:00-12:00",
                "summary": "Quiere trabajar organización de tiempos, proyecto de vida y manejo de estrés escolar.",
                "api": False, "issues": ["PROYECTO DE VIDA"]
            },
            {
                "acc": "320001006", "name": "Emiliano Vargas Ruiz", "email": "emiliano.vargas@odonto.unam.mx",
                "gender": "Masculino", "age": 23, "career": "Cirujano Dentista", "status": models.CaseStatusEnum.WAITING,
                "source": "manual", "therapist": None, "weeks_ago": 2, "urgency": "Bien",
                "horario": "Jueves 10:00-13:00",
                "summary": "Solicita orientación para mejorar habilidades de comunicación con pares y familia.",
                "api": False, "issues": ["PROBLEMAS PARA RELACIONARSE CON PARES"]
            },

            # --- ASIGNADOS (3: esperando primera sesión) ---
            {
                "acc": "320001007", "name": "Renata Castillo Ortiz", "email": "renata.castillo@odonto.unam.mx",
                "gender": "Femenino", "age": 21, "career": "Cirujano Dentista", "status": models.CaseStatusEnum.ASSIGNED,
                "source": "limesurvey", "therapist": th_od_1, "weeks_ago": 1, "urgency": "Mal",
                "horario": "Lunes 10:00-12:00",
                "summary": "Conflictos de pareja y ansiedad académica en sexto semestre.",
                "api": False, "issues": ["PROBLEMAS DE PAREJA", "ANSIEDAD"]
            },
            {
                "acc": "320001008", "name": "Sebastián Flores Díaz", "email": "sebastian.flores@odonto.unam.mx",
                "gender": "Masculino", "age": 22, "career": "Cirujano Dentista", "status": models.CaseStatusEnum.ASSIGNED,
                "source": "api", "therapist": th_od_2, "weeks_ago": 1, "urgency": "Muy mal",
                "horario": "Miércoles 15:00-17:00",
                "summary": "Contención inicial en API por sobrecarga emocional; asignado para seguimiento breve.",
                "api": True, "issues": ["ANSIEDAD", "SOLEDAD"]
            },
            {
                "acc": "320001009", "name": "Ximena Navarro Peña", "email": "ximena.navarro@odonto.unam.mx",
                "gender": "Femenino", "age": 19, "career": "Cirujano Dentista", "status": models.CaseStatusEnum.ASSIGNED,
                "source": "limesurvey", "therapist": th_od_1, "weeks_ago": 2, "urgency": "Regular",
                "horario": "Viernes 11:00-13:00",
                "summary": "Inseguridad con su autoestima e imagen corporal al iniciar prácticas clínicas.",
                "api": False, "issues": ["PROBLEMAS AUTOESTIMA/ IMAGEN"]
            },

            # --- ACTIVOS EN TERAPIA (5: con sesiones pasadas, próximas y canceladas) ---
            {
                "acc": "320001010", "name": "Lucía Domínguez León", "email": "lucia.dominguez@odonto.unam.mx",
                "gender": "Femenino", "age": 22, "career": "Cirujano Dentista", "status": models.CaseStatusEnum.ACTIVE,
                "source": "limesurvey", "therapist": th_od_1, "weeks_ago": 4, "urgency": "Mal",
                "horario": "Lunes 11:00-12:00",
                "summary": "Seguimiento psicoterapéutico por ansiedad generalizada y exigencia académica.",
                "api": False, "issues": ["ANSIEDAD", "PROBLEMAS ACADÉMICOS"], "n_done": 4, "n_cancel": 1, "n_sched": 2
            },
            {
                "acc": "320001011", "name": "Andrés Guzmán Silva", "email": "andres.guzman@odonto.unam.mx",
                "gender": "Masculino", "age": 23, "career": "Cirujano Dentista", "status": models.CaseStatusEnum.ACTIVE,
                "source": "api", "therapist": th_od_1, "weeks_ago": 4, "urgency": "Muy mal",
                "horario": "Martes 16:00-17:00",
                "summary": "Ingresó por contención API y continúa en terapia semanal con evolución favorable.",
                "api": True, "issues": ["TRISTEZA", "PROBLEMAS FAMILIARES"], "n_done": 5, "n_cancel": 0, "n_sched": 2, "psiquiatria": True
            },
            {
                "acc": "320001012", "name": "Fernanda Morales Soto", "email": "fernanda.morales@odonto.unam.mx",
                "gender": "Femenino", "age": 20, "career": "Cirujano Dentista", "status": models.CaseStatusEnum.ACTIVE,
                "source": "limesurvey", "therapist": th_od_2, "weeks_ago": 3, "urgency": "Mal",
                "horario": "Miércoles 10:00-11:00",
                "summary": "Acompañamiento por dificultades familiares y sentimientos de soledad.",
                "api": False, "issues": ["PROBLEMAS FAMILIARES", "SOLEDAD"], "n_done": 3, "n_cancel": 1, "n_sched": 2
            },
            {
                "acc": "320001013", "name": "Santiago Reyes Pardo", "email": "santiago.reyes@odonto.unam.mx",
                "gender": "Masculino", "age": 24, "career": "Cirujano Dentista", "status": models.CaseStatusEnum.ACTIVE,
                "source": "limesurvey", "therapist": th_od_2, "weeks_ago": 3, "urgency": "Regular",
                "horario": "Jueves 13:00-14:00",
                "summary": "Proceso activo enfocado en proyecto de vida y cierre de licenciatura.",
                "api": False, "issues": ["PROYECTO DE VIDA", "ANSIEDAD"], "n_done": 3, "n_cancel": 0, "n_sched": 1
            },
            {
                "acc": "320001014", "name": "Mariana Salazar Ponce", "email": "mariana.salazar@odonto.unam.mx",
                "gender": "Femenino", "age": 21, "career": "Cirujano Dentista", "status": models.CaseStatusEnum.ACTIVE,
                "source": "limesurvey", "therapist": th_od_1, "weeks_ago": 2, "urgency": "Mal",
                "horario": "Viernes 10:00-11:00",
                "summary": "Trabajo clínico sobre autoestima, duelo y manejo de estrés clínico.",
                "api": False, "issues": ["PÉRDIDAS / DUELOS", "PROBLEMAS AUTOESTIMA/ IMAGEN"], "n_done": 2, "n_cancel": 0, "n_sched": 2
            },

            # --- FINALIZADOS / CERRADOS (2) ---
            {
                "acc": "320001015", "name": "Paola Jiménez Acosta", "email": "paola.jimenez@odonto.unam.mx",
                "gender": "Femenino", "age": 24, "career": "Cirujano Dentista", "status": models.CaseStatusEnum.CLOSED,
                "source": "limesurvey", "therapist": th_od_1, "weeks_ago": 5, "urgency": "Regular",
                "horario": "Lunes 13:00-14:00",
                "summary": "Concluyó exitosamente proceso breve de 6 sesiones con mejoría reportada en CRES-4.",
                "api": False, "issues": ["ANSIEDAD", "PROYECTO DE VIDA"], "n_done": 6, "n_cancel": 0, "n_sched": 0
            },
            {
                "acc": "320001016", "name": "Carlos Ortega Méndez", "email": "carlos.ortega@odonto.unam.mx",
                "gender": "Masculino", "age": 23, "career": "Cirujano Dentista", "status": models.CaseStatusEnum.CLOSED,
                "source": "api", "therapist": th_od_2, "weeks_ago": 5, "urgency": "Mal",
                "horario": "Martes 11:00-12:00",
                "summary": "Derivado de API, completó 5 sesiones de seguimiento y egresó estable.",
                "api": True, "issues": ["TRISTEZA", "ANSIEDAD"], "n_done": 5, "n_cancel": 1, "n_sched": 0
            },

            # --- CANCELADOS / ABANDONO (2) ---
            {
                "acc": "320001017", "name": "Daniela Romero Ibarra", "email": "daniela.romero@odonto.unam.mx",
                "gender": "Femenino", "age": 20, "career": "Cirujano Dentista", "status": models.CaseStatusEnum.CANCELLED,
                "source": "limesurvey", "therapist": th_od_2, "weeks_ago": 4, "urgency": "Regular",
                "horario": "Jueves 16:00-17:00",
                "summary": "Interrumpió proceso por cambio de horario de clínica vespertina.",
                "api": False, "issues": ["PROBLEMAS ACADÉMICOS"], "n_done": 1, "n_cancel": 2, "n_sched": 0
            },
            {
                "acc": "320001018", "name": "Jorge Espinosa Lara", "email": "jorge.espinosa@odonto.unam.mx",
                "gender": "Masculino", "age": 21, "career": "Cirujano Dentista", "status": models.CaseStatusEnum.CANCELLED,
                "source": "limesurvey", "therapist": th_od_1, "weeks_ago": 3, "urgency": "Bien",
                "horario": "Viernes 14:00-15:00",
                "summary": "No respondió correos de confirmación tras asignación inicial.",
                "api": False, "issues": [], "n_done": 0, "n_cancel": 1, "n_sched": 0
            },
        ]

        created_cases = 0
        for idx, st in enumerate(dummy_students):
            part = db.query(models.Participant).filter(models.Participant.student_account == st["acc"]).first()
            meta = {
                "resumen_caso": st["summary"],
                "sentimiento": st["urgency"],
                "horarios_disponibles": st["horario"],
                "derivado_de_api": bool(st["api"]),
            }
            if not part:
                part = models.Participant(
                    full_name=st["name"],
                    student_account=st["acc"],
                    email=st["email"],
                    phone=f"554100{1000 + idx}",
                    gender=st["gender"],
                    faculty=site_odonto.name,
                    career=st["career"],
                    site_id=site_odonto.id,
                    anonymous_folio=f"{site_odonto.id:02d}{90000 + idx}",
                    metadata_json=meta,
                    limesurvey_summary=st["summary"],
                )
                db.add(part)
                db.commit()
                db.refresh(part)

            case = db.query(models.Case).filter(
                models.Case.participant_id == part.id,
                models.Case.site_id == site_odonto.id
            ).first()
            created_dt = now - timedelta(days=st["weeks_ago"] * 7 + (idx % 3))
            if not case:
                case = models.Case(
                    participant_id=part.id,
                    site_id=site_odonto.id,
                    therapist_id=st["therapist"].id if st["therapist"] else None,
                    coordinator_id=coord_od.id,
                    status=st["status"],
                    intake_source=st["source"],
                    created_at=created_dt,
                    closed_at=(now - timedelta(days=3)) if st["status"] == models.CaseStatusEnum.CLOSED else None,
                )
                db.add(case)
                db.commit()
                db.refresh(case)
                created_cases += 1

            # CaseProcessData
            proc = db.query(models.CaseProcessData).filter(models.CaseProcessData.case_id == case.id).first()
            n_done = st.get("n_done", 0)
            n_cancel = st.get("n_cancel", 0)
            n_sched = st.get("n_sched", 0)
            est_map = {
                models.CaseStatusEnum.WAITING: "No respondió correo",
                models.CaseStatusEnum.ASSIGNED: "En tratamiento",
                models.CaseStatusEnum.ACTIVE: "En tratamiento",
                models.CaseStatusEnum.CLOSED: "En tratamiento",
                models.CaseStatusEnum.CANCELLED: "Abandono",
            }
            if not proc:
                proc = models.CaseProcessData(
                    case_id=case.id,
                    fecha_solicitud=created_dt.date(),
                    fecha_inicio=(created_dt + timedelta(days=3)).date() if n_done > 0 else None,
                    semestre_inicio="2026-2",
                    edad=st["age"],
                    sexo=st["gender"],
                    ano_cursa=max(1, min(5, st["age"] - 17)),
                    sesiones_totales=n_done,
                    inasistencias=n_cancel,
                    horas_padres=1 if st["api"] else 0,
                    horas_clinicas_actual=n_done + n_cancel,
                    horas_clinicas_anterior=0,
                    sesiones_seguimiento=1 if st["status"] == models.CaseStatusEnum.CLOSED else 0,
                    estatus_proceso=est_map.get(st["status"], "En tratamiento"),
                    fecha_finalizacion=(now - timedelta(days=3)).date() if st["status"] == models.CaseStatusEnum.CLOSED else None,
                    semestre_finalizacion="2026-2" if st["status"] == models.CaseStatusEnum.CLOSED else None,
                    tuvo_intervencion_api=bool(st["api"]),
                    sesiones_api=1 if st["api"] else 0,
                    canalizacion_psiquiatria=bool(st.get("psiquiatria", False)),
                )
                db.add(proc)
                db.commit()

            # Sessions & Appointments (only create if none exist yet for this case)
            existing_sess = db.query(models.Session).filter(models.Session.case_id == case.id).count()
            if existing_sess == 0 and (n_done + n_cancel + n_sched) > 0 and st["therapist"]:
                th_id = st["therapist"].id
                # Completed sessions spread over past weeks
                for s_i in range(n_done):
                    s_dt = (now - timedelta(days=(n_done - s_i) * 7)).replace(hour=10 + (idx % 5), minute=0, second=0, microsecond=0)
                    db.add(models.Session(
                        case_id=case.id,
                        session_date=s_dt,
                        modality=models.ModalityEnum.IN_PERSON if s_i % 2 == 0 else models.ModalityEnum.ONLINE,
                        therapist_notes=f"Sesión #{s_i+1} completada. Evolución clínica favorable.",
                        status="completed",
                        worked_issues={k: True for k in st["issues"]}
                    ))
                    db.add(models.Appointment(
                        therapist_id=th_id,
                        case_id=case.id,
                        start_time=s_dt,
                        end_time=s_dt + timedelta(hours=1),
                        status="completed",
                        notes=f"Sesión #{s_i+1} - {st['name']}"
                    ))
                # Cancelled sessions
                for c_i in range(n_cancel):
                    c_dt = (now - timedelta(days=(c_i + 1) * 9)).replace(hour=14, minute=0, second=0, microsecond=0)
                    db.add(models.Session(
                        case_id=case.id,
                        session_date=c_dt,
                        modality=models.ModalityEnum.ONLINE,
                        therapist_notes="Paciente canceló por examen práctico.",
                        status="cancelled",
                        worked_issues={}
                    ))
                    db.add(models.Appointment(
                        therapist_id=th_id,
                        case_id=case.id,
                        start_time=c_dt,
                        end_time=c_dt + timedelta(hours=1),
                        status="cancelled",
                        notes=f"Cancelada - {st['name']}"
                    ))
                # Upcoming scheduled sessions (next 1–10 days)
                for u_i in range(n_sched):
                    u_dt = (now + timedelta(days=1 + u_i * 7 + (idx % 3))).replace(hour=11 + (idx % 4), minute=0, second=0, microsecond=0)
                    db.add(models.Session(
                        case_id=case.id,
                        session_date=u_dt,
                        modality=models.ModalityEnum.IN_PERSON,
                        therapist_notes="Sesión de seguimiento programada.",
                        status="scheduled",
                        worked_issues={}
                    ))
                    db.add(models.Appointment(
                        therapist_id=th_id,
                        case_id=case.id,
                        start_time=u_dt,
                        end_time=u_dt + timedelta(hours=1),
                        status="scheduled",
                        notes=f"Seguimiento - {st['name']}"
                    ))
                db.commit()

        # 5. Feedback semanal de Clima de Terapeutas (Odontología y Ciencias)
        iso_now = now.isocalendar()
        feedback_entries = [
            (th_od_1.id, iso_now.year, max(1, iso_now.week - 2), 4, 8),
            (th_od_1.id, iso_now.year, max(1, iso_now.week - 1), 3, 9),
            (th_od_1.id, iso_now.year, iso_now.week, 3, 9),
            (th_od_2.id, iso_now.year, max(1, iso_now.week - 2), 5, 7),
            (th_od_2.id, iso_now.year, max(1, iso_now.week - 1), 4, 8),
            (th_od_2.id, iso_now.year, iso_now.week, 3, 9),
            (th_ci_1.id, iso_now.year, max(1, iso_now.week - 1), 4, 8),
            (th_ci_1.id, iso_now.year, iso_now.week, 3, 9),
            (th_ci_2.id, iso_now.year, max(1, iso_now.week - 1), 5, 8),
            (th_ci_2.id, iso_now.year, iso_now.week, 4, 9),
        ]
        for tid, yr, wk, q1, q2 in feedback_entries:
            exists = db.query(models.TherapistFeedback).filter(
                models.TherapistFeedback.therapist_id == tid,
                models.TherapistFeedback.year == yr,
                models.TherapistFeedback.week == wk,
            ).first()
            if not exists:
                db.add(models.TherapistFeedback(
                    therapist_id=tid,
                    year=yr,
                    week=wk,
                    q1_score=q1,
                    q2_score=q2,
                ))
        db.commit()

        print(f"OK! Demo listo: Ciencias (site={site_ciencias.id}, 2 terapeutas) y Odontología (site={site_odonto.id}, 2 terapeutas, {created_cases} nuevos casos dummy creados / 18 totales).")
    finally:
        db.close()


if __name__ == "__main__":
    main()
