from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Dict, Any

import models, schemas, auth
from database import get_db

router = APIRouter(
    prefix="/cases",
    tags=["cases"],
)

@router.get("/", response_model=List[schemas.CaseResponse])
def get_cases(
    skip: int = 0, limit: int = 100, 
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_active_user)
):
    query = db.query(models.Case)
    
    if current_user.role == models.RoleEnum.COORDINATOR:
        query = query.filter(models.Case.site_id == current_user.site_id)
    elif current_user.role in [models.RoleEnum.THERAPIST, models.RoleEnum.API_THERAPIST]:
        query = query.filter(models.Case.therapist_id == current_user.id)
        
    return query.offset(skip).limit(limit).all()

@router.post("/api-walkin", response_model=schemas.CaseResponse)
def create_api_walkin_case(
    walkin: schemas.ApiWalkinCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_active_user)
):
    """
    Permite a cualquier terapeuta, personal de API o coordinador llenar el formulario completo
    del 'Protocolo API (Contención)' tanto para un alumno nuevo como para un paciente existente,
    guardando la ficha en el Historial de Evaluaciones Clínicas, actualizando CaseProcessData
    y derivándolo a la Lista de Espera si se marca 'Se refiere a psicoterapia en ESPORA = Sí'.
    """
    site_id = current_user.site_id
    if not site_id:
        first_site = db.query(models.Site).first()
        site_id = first_site.id if first_site else 1
    site_obj = db.query(models.Site).filter(models.Site.id == site_id).first()

    clean_acc = walkin.student_account.strip()
    clean_email = (walkin.email or "").strip() or f"{clean_acc}@alumno.unam.mx"
    sexo_final = walkin.sexo_otro.strip() if (walkin.sexo == "Otro" and walkin.sexo_otro) else (walkin.sexo or "No especificado")
    padres_final = walkin.contacto_padres_otro.strip() if (walkin.contacto_padres == "Otro" and walkin.contacto_padres_otro) else (walkin.contacto_padres or "No")
    ggt = walkin.grado_grupo_turno or " / ".join(x for x in [walkin.grado, walkin.grupo, walkin.turno] if x)

    summary_parts = [
        f"**[PROTOCOLO API - {walkin.tipo_intervencion.upper()}]**",
        f"**Motivo contención:** {walkin.motivo_contencion.strip()}",
    ]
    if walkin.quien_refiere:
        summary_parts.append(f"**Refiere:** {walkin.quien_refiere.strip()}")
    if ggt:
        summary_parts.append(f"**Grado/Grupo/Turno:** {ggt}")
    if walkin.canalizacion_externa and walkin.canalizacion_externa_cual:
        summary_parts.append(f"**Canalización:** {walkin.canalizacion_externa_cual.strip()}")
    if walkin.observaciones:
        summary_parts.append(f"**Observaciones API:** {walkin.observaciones.strip()}")
    api_summary = " | ".join(summary_parts)

    urgency_map = {
        "Crisis": "Muy mal",
        "Emergencia": "Muy mal",
        "Urgencia": "Mal",
        "Valoración": "Regular",
        "Seguimiento": "Regular",
        "Solicitud de información": "Bien",
    }
    sentimiento_equiv = urgency_map.get(walkin.tipo_intervencion, "Mal")

    participant = None
    db_case = None
    if walkin.existing_case_id:
        db_case = db.query(models.Case).filter(models.Case.id == walkin.existing_case_id).first()
        if db_case:
            participant = db_case.participant

    if not participant:
        participant = db.query(models.Participant).filter(models.Participant.student_account == clean_acc).first()

    existing_meta = dict(participant.metadata_json or {}) if participant else {}
    metadata_payload = {
        **existing_meta,
        "resumen_caso": api_summary,
        "sentimiento": existing_meta.get("sentimiento") or sentimiento_equiv,
        "motivo": walkin.motivo_contencion.strip(),
        "tipo_intervencion_api": walkin.tipo_intervencion,
        "quien_refiere_api": walkin.quien_refiere or "",
        "grado_grupo_turno": ggt,
        "observaciones_api": walkin.observaciones or "",
        "horarios_disponibles": existing_meta.get("horarios_disponibles") or "Derivado de Protocolo API",
        "derivado_de_api": True,
    }

    if not participant:
        participant = models.Participant(
            full_name=walkin.full_name.strip(),
            student_account=clean_acc,
            email=clean_email,
            phone=walkin.phone,
            gender=sexo_final,
            emergency_contact_name=walkin.emergency_contact_name,
            emergency_contact_phone=walkin.emergency_contact_phone,
            faculty=site_obj.name if site_obj else "Sede ESPORA",
            site_id=site_id,
            metadata_json=metadata_payload,
            limesurvey_summary=api_summary
        )
        db.add(participant)
        db.commit()
        db.refresh(participant)
        participant.anonymous_folio = f"{site_id:02d}{participant.id:05d}"
        db.commit()
        db.refresh(participant)
    else:
        participant.full_name = walkin.full_name.strip() or participant.full_name
        if walkin.phone:
            participant.phone = walkin.phone
        if walkin.emergency_contact_name:
            participant.emergency_contact_name = walkin.emergency_contact_name
        if walkin.emergency_contact_phone:
            participant.emergency_contact_phone = walkin.emergency_contact_phone
        participant.metadata_json = metadata_payload
        participant.limesurvey_summary = api_summary
        db.commit()

    pasar_a_espera = bool(walkin.derivar_a_lista_espera or (walkin.refiere_psicoterapia_espora and not walkin.tiene_terapeuta_asignado))

    if not db_case:
        db_case = db.query(models.Case).filter(
            models.Case.participant_id == participant.id,
            models.Case.status.in_([models.CaseStatusEnum.WAITING, models.CaseStatusEnum.ASSIGNED, models.CaseStatusEnum.ACTIVE])
        ).order_by(models.Case.id.desc()).first()

    if not db_case:
        db_case = models.Case(
            participant_id=participant.id,
            site_id=site_id,
            therapist_id=None if pasar_a_espera else current_user.id,
            status=models.CaseStatusEnum.WAITING if pasar_a_espera else models.CaseStatusEnum.ACTIVE,
            intake_source="api"
        )
        db.add(db_case)
        db.commit()
        db.refresh(db_case)
    else:
        db_case.intake_source = "api"
        if pasar_a_espera:
            db_case.status = models.CaseStatusEnum.WAITING
            db_case.therapist_id = None
        db.commit()
        db.refresh(db_case)

    proc = db.query(models.CaseProcessData).filter(models.CaseProcessData.case_id == db_case.id).first()
    hrs_int = int(round(walkin.horas_clinicas or 1))
    if not proc:
        proc = models.CaseProcessData(
            case_id=db_case.id,
            semestre_inicio=walkin.semestre_atencion,
            edad=walkin.edad,
            sexo=sexo_final,
            tuvo_intervencion_api=True,
            sesiones_api=1,
            horas_clinicas_actual=hrs_int,
            canalizacion_otra=walkin.canalizacion_externa,
            canalizacion_otra_cual=walkin.canalizacion_externa_cual,
            intervencion_espora_comunitaria=walkin.intervencion_comunitaria,
            intervencion_espora_comunitaria_cual=walkin.intervencion_comunitaria_cual,
            estatus_proceso="En tratamiento"
        )
        db.add(proc)
    else:
        proc.tuvo_intervencion_api = True
        proc.sesiones_api = (proc.sesiones_api or 0) + 1
        proc.horas_clinicas_actual = (proc.horas_clinicas_actual or 0) + hrs_int
        if walkin.edad:
            proc.edad = walkin.edad
        if walkin.sexo:
            proc.sexo = sexo_final
        if walkin.semestre_atencion and not proc.semestre_inicio:
            proc.semestre_inicio = walkin.semestre_atencion
        if walkin.canalizacion_externa:
            proc.canalizacion_otra = True
            proc.canalizacion_otra_cual = walkin.canalizacion_externa_cual
        if walkin.intervencion_comunitaria:
            proc.intervencion_espora_comunitaria = True
            proc.intervencion_espora_comunitaria_cual = walkin.intervencion_comunitaria_cual

    # Guardar también como FormSubmission en el Historial de Evaluaciones Clínicas del expediente
    template_name = "Protocolo de Atención API (Contención)"
    template = db.query(models.FormTemplate).filter(models.FormTemplate.name == template_name).first()
    if not template:
        template = models.FormTemplate(
            name=template_name,
            description="Registro clínico de contención / atención API"
        )
        db.add(template)
        db.commit()
        db.refresh(template)

    submission = models.FormSubmission(
        form_template_id=template.id,
        participant_id=participant.id,
        case_id=db_case.id,
        submitted_by_id=current_user.id
    )
    db.add(submission)
    db.flush()

    api_fields = [
        ("semestre_atencion", "Semestre de atención", walkin.semestre_atencion),
        ("fecha_atencion", "Fecha de atención", walkin.fecha_atencion),
        ("edad", "Edad", walkin.edad),
        ("grado_grupo_turno", "Grado / Grupo / Turno", ggt),
        ("sexo", "Sexo", sexo_final),
        ("contacto_emergencia", "Contacto de emergencia", f"{walkin.emergency_contact_name or ''} ({walkin.emergency_contact_phone or ''})".strip(" ()")),
        ("quien_refiere", "Quién lo refiere a API", walkin.quien_refiere),
        ("motivo_contencion", "Motivo principal de contención", walkin.motivo_contencion),
        ("tipo_intervencion", "Tipo de intervención", walkin.tipo_intervencion),
        ("horas_clinicas", "Horas clínicas invertidas", walkin.horas_clinicas),
        ("contacto_padres", "Se contacta a padres/tutores", padres_final),
        ("canalizacion_externa", "Canalización a otra institución o servicio", walkin.canalizacion_externa_cual if walkin.canalizacion_externa else "No"),
        ("refiere_psicoterapia_espora", "Se refiere a psicoterapia en ESPORA", "Sí" if walkin.refiere_psicoterapia_espora else "No"),
        ("observaciones", "Observaciones", walkin.observaciones),
        ("terapeuta_asignado", "¿Ya tiene asignado a un terapeuta Espora?", walkin.nombre_terapeuta_asignado if walkin.tiene_terapeuta_asignado else "No"),
        ("intervencion_comunitaria", "Intervención de Espora Comunitaria", walkin.intervencion_comunitaria_cual if walkin.intervencion_comunitaria else "No"),
    ]
    for f_key, f_label, f_val in api_fields:
        if f_val is None or str(f_val).strip() == "":
            continue
        field = db.query(models.FormField).filter(
            models.FormField.form_template_id == template.id,
            models.FormField.name == f_key
        ).first()
        if not field:
            field = models.FormField(
                form_template_id=template.id,
                name=f_key,
                label=f_label,
                field_type=models.FieldTypeEnum.STRING
            )
            db.add(field)
            db.flush()
        db.add(models.FormFieldValue(
            form_submission_id=submission.id,
            form_field_id=field.id,
            value_text=str(f_val)
        ))

    db.commit()
    db.refresh(db_case)
    return db_case

@router.post("/manual", response_model=schemas.CaseResponse)
def create_manual_case(
    participant_data: schemas.ParticipantCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.require_role([models.RoleEnum.ADMIN, models.RoleEnum.COORDINATOR]))
):
    # Ensure coordinators only create patients for their site
    if current_user.role == models.RoleEnum.COORDINATOR:
        participant_data.site_id = current_user.site_id

    # Create participant
    db_participant = models.Participant(**participant_data.dict())
    db.add(db_participant)
    db.commit()
    db.refresh(db_participant)

    # Create case
    db_case = models.Case(
        participant_id=db_participant.id,
        site_id=participant_data.site_id,
        status=models.CaseStatusEnum.WAITING,
        intake_source="manual"
    )
    db.add(db_case)
    db.commit()
    db.refresh(db_case)

    return db_case

@router.post("/bulk", response_model=Dict[str, Any])
def create_manual_cases_bulk(
    participants_data: List[schemas.ParticipantCreate],
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.require_role([models.RoleEnum.ADMIN, models.RoleEnum.COORDINATOR]))
):
    success_count = 0
    errors = []
    
    for i, p_data in enumerate(participants_data):
        try:
            if current_user.role == models.RoleEnum.COORDINATOR:
                p_data.site_id = current_user.site_id

            # Create participant
            db_participant = models.Participant(**p_data.dict())
            db.add(db_participant)
            db.flush() # flush to get participant id without committing full transaction yet

            # Create case
            db_case = models.Case(
                participant_id=db_participant.id,
                site_id=p_data.site_id,
                status=models.CaseStatusEnum.WAITING,
                intake_source="manual_bulk"
            )
            db.add(db_case)
            success_count += 1
        except Exception as e:
            errors.append(f"Row {i+1}: Error creando consultante {p_data.full_name}. Detalles: {str(e)}")
            db.rollback()
            # If one fails we continue with the rest, but must ensure session gets clean state if needed, though rollback handles it for the failed item
            
    db.commit()
    return {"success_count": success_count, "errors": errors}

@router.put("/{case_id}", response_model=schemas.CaseResponse)
def update_case(
    case_id: int,
    case_update: schemas.CaseUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.require_role([models.RoleEnum.ADMIN, models.RoleEnum.COORDINATOR]))
):
    db_case = db.query(models.Case).filter(models.Case.id == case_id).first()
    if not db_case:
        raise HTTPException(status_code=404, detail="Case not found")
        
    if current_user.role == models.RoleEnum.COORDINATOR and db_case.site_id != current_user.site_id:
        raise HTTPException(status_code=403, detail="Not authorized to update cases for this site")
        
    update_data = case_update.dict(exclude_unset=True)
    for key, value in update_data.items():
        setattr(db_case, key, value)
        
    db.commit()
    db.refresh(db_case)
    return db_case

@router.put("/{case_id}/participant", response_model=schemas.ParticipantResponse)
def update_participant(
    case_id: int,
    participant_update: schemas.ParticipantUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.require_role([models.RoleEnum.ADMIN, models.RoleEnum.COORDINATOR]))
):
    db_case = db.query(models.Case).filter(models.Case.id == case_id).first()
    if not db_case or not db_case.participant:
        raise HTTPException(status_code=404, detail="Participant not found")
        
    if current_user.role == models.RoleEnum.COORDINATOR and db_case.site_id != current_user.site_id:
        raise HTTPException(status_code=403, detail="Not authorized to update participant for this site")
        
    db_participant = db_case.participant
    update_data = participant_update.dict(exclude_unset=True)
    for key, value in update_data.items():
        setattr(db_participant, key, value)
        
    db.commit()
    db.refresh(db_participant)
    return db_participant

@router.post("/{case_id}/sessions", response_model=schemas.SessionResponse)
def create_session(
    case_id: int,
    session: schemas.SessionCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.require_role([models.RoleEnum.ADMIN, models.RoleEnum.THERAPIST]))
):
    db_case = db.query(models.Case).filter(models.Case.id == case_id).first()
    if not db_case:
        raise HTTPException(status_code=404, detail="Case not found")
        
    if current_user.role == models.RoleEnum.THERAPIST and db_case.therapist_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to add sessions for this case")
        
    db_session = models.Session(**session.dict())
    db.add(db_session)
    db.commit()
    db.refresh(db_session)

    # Automatically send email on first scheduled session
    if db_case.status == models.CaseStatusEnum.ASSIGNED:
        db_case.status = models.CaseStatusEnum.ACTIVE
        db.commit()
        db.refresh(db_case)

        # Send email
        import smtplib
        from email.message import EmailMessage
        from config import settings
        
        participant_email = db_case.participant.email
        msg = EmailMessage()
        msg.set_content(
            f"Hola {db_case.participant.full_name},\n\n"
            f"Tu terapeuta ha sido asignado y tienes una cita programada para el {session.session_date.strftime('%d/%m/%Y a las %H:%M')}.\n\n"
            f"Modalidad: {session.modality.value if session.modality else 'Por definir'}\n\n"
            f"Saludos,\nPrograma ESPORA"
        )
        msg['Subject'] = 'Confirmación de cita - Programa ESPORA'
        msg['From'] = settings.mail_sender
        msg['To'] = participant_email

        try:
            with smtplib.SMTP(settings.mail_server, settings.mail_port) as server:
                server.send_message(msg)
        except Exception as e:
            print(f"Failed to send email: {e}")

    return db_session

@router.get("/{case_id}/process-data", response_model=schemas.CaseProcessDataResponse)
def get_case_process_data(
    case_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_active_user)
):
    case = db.query(models.Case).filter(models.Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
        
    # Check permissions
    if current_user.role == models.RoleEnum.THERAPIST and case.therapist_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to access this case's data")
    if current_user.role == models.RoleEnum.COORDINATOR and case.site_id != current_user.site_id:
        raise HTTPException(status_code=403, detail="Not authorized to access cases outside your site")
        
    process_data = db.query(models.CaseProcessData).filter(models.CaseProcessData.case_id == case_id).first()
    
    # Calculate auto-filled values from sessions & participant
    from datetime import datetime
    sessions = sorted(case.sessions, key=lambda s: s.session_date)
    
    completed_count = sum(1 for s in sessions if s.status == "completed")
    cancelled_count = sum(1 for s in sessions if s.status == "cancelled")
    
    first_date = sessions[0].session_date if sessions else None
    last_date = None
    if case.status == models.CaseStatusEnum.CLOSED or case.closed_at:
        last_date = case.closed_at or (sessions[-1].session_date if sessions else None)
        
    def get_sem(dt):
        if not dt:
            return None
        year = dt.year
        month = dt.month
        if 1 <= month <= 6:
            return f"{year}-2"
        else:
            return f"{year}-1"
            
    sem_ini = get_sem(first_date)
    sem_fin = get_sem(last_date)
    
    now = datetime.now()
    current_sem = get_sem(now)
    prev_year = now.year
    if now.month <= 6:
        prev_sem = f"{prev_year - 1}-1"
    else:
        prev_sem = f"{prev_year}-2"
        
    horas_act = 0
    horas_ant = 0
    for s in sessions:
        s_sem = get_sem(s.session_date)
        if s_sem == current_sem:
            horas_act += 1
        elif s_sem == prev_sem:
            horas_ant += 1
            
    sex = case.participant.gender if case.participant else None
    
    if not process_data:
        # First time creation, populate everything
        process_data = models.CaseProcessData(
            case_id=case_id,
            fecha_inicio=first_date,
            semestre_inicio=sem_ini,
            sexo=sex,
            sesiones_totales=completed_count,
            inasistencias=cancelled_count,
            horas_clinicas_actual=horas_act,
            horas_clinicas_anterior=horas_ant,
            fecha_finalizacion=last_date,
            semestre_finalizacion=sem_fin
        )
        db.add(process_data)
        db.commit()
        db.refresh(process_data)
    else:
        # Update dynamically calculated values only if they are not manually modified
        # If the values are 0 or Null in DB, we can auto-fill them
        updated = False
        if process_data.sesiones_totales is None or process_data.sesiones_totales == 0:
            process_data.sesiones_totales = completed_count
            updated = True
        if process_data.inasistencias is None or process_data.inasistencias == 0:
            process_data.inasistencias = cancelled_count
            updated = True
        if process_data.horas_clinicas_actual is None or process_data.horas_clinicas_actual == 0:
            process_data.horas_clinicas_actual = horas_act
            updated = True
        if process_data.horas_clinicas_anterior is None or process_data.horas_clinicas_anterior == 0:
            process_data.horas_clinicas_anterior = horas_ant
            updated = True
        if not process_data.fecha_inicio and first_date:
            process_data.fecha_inicio = first_date
            process_data.semestre_inicio = sem_ini
            updated = True
        if not process_data.fecha_finalizacion and last_date:
            process_data.fecha_finalizacion = last_date
            process_data.semestre_finalizacion = sem_fin
            updated = True
        if not process_data.sexo and sex:
            process_data.sexo = sex
            updated = True
            
        if updated:
            db.commit()
            db.refresh(process_data)
            
    return process_data

@router.put("/{case_id}/process-data", response_model=schemas.CaseProcessDataResponse)
def update_case_process_data(
    case_id: int,
    data_in: schemas.CaseProcessDataUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_active_user)
):
    case = db.query(models.Case).filter(models.Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
        
    # Check permissions
    if current_user.role == models.RoleEnum.THERAPIST and case.therapist_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to modify this case's data")
    if current_user.role == models.RoleEnum.COORDINATOR and case.site_id != current_user.site_id:
        raise HTTPException(status_code=403, detail="Not authorized to modify cases outside your site")
        
    process_data = db.query(models.CaseProcessData).filter(models.CaseProcessData.case_id == case_id).first()
    if not process_data:
        process_data = models.CaseProcessData(case_id=case_id)
        db.add(process_data)
        db.flush()
        
    update_dict = data_in.model_dump(exclude_unset=True)
    for key, value in update_dict.items():
        setattr(process_data, key, value)
        
    db.commit()
    db.refresh(process_data)
    return process_data

@router.post("/{case_id}/send-email")
def send_case_email(
    case_id: int,
    email_req: schemas.CaseSendEmailRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_active_user)
):
    case = db.query(models.Case).filter(models.Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Caso no encontrado")

    # Check permissions
    if current_user.role == models.RoleEnum.THERAPIST and case.therapist_id != current_user.id:
        raise HTTPException(status_code=403, detail="No tienes autorización para enviar correos en este caso")
    if current_user.role == models.RoleEnum.COORDINATOR and case.site_id != current_user.site_id:
        raise HTTPException(status_code=403, detail="No tienes autorización para operar en sedes distintas a la tuya")

    target_email = email_req.recipient_email or (case.participant.email if case.participant else None)
    if not target_email:
        raise HTTPException(status_code=400, detail="El consultante no tiene un correo electrónico registrado")

    import smtplib
    from email.message import EmailMessage
    from config import settings

    msg = EmailMessage()
    msg.set_content(email_req.body)
    msg['Subject'] = email_req.subject
    msg['From'] = settings.mail_sender or current_user.email
    msg['Reply-To'] = current_user.email or settings.mail_sender
    msg['To'] = target_email

    sent_via = settings.mail_server
    try:
        with smtplib.SMTP(settings.mail_server, settings.mail_port, timeout=10) as server:
            if settings.mail_use_tls:
                server.starttls()
            if settings.mail_username and settings.mail_password:
                server.login(settings.mail_username, settings.mail_password)
            server.send_message(msg)
    except Exception as smtp_err:
        # Guardar copia en Mailpit local si la cuenta de Google Workspace aún pide primer inicio de sesión o App Password
        try:
            with smtplib.SMTP("mailpit", 1025, timeout=5) as local_srv:
                local_srv.send_message(msg)
            sent_via = f"mailpit (aviso Google SMTP: {str(smtp_err)[:90]})"
        except Exception:
            raise HTTPException(status_code=500, detail=f"Error al enviar el correo a través del servidor SMTP: {str(smtp_err)}")

    return {
        "status": "success",
        "message": f"Correo enviado exitosamente a {target_email} ({sent_via})",
        "recipient": target_email
    }


@router.post("/{case_id}/refer_from_api", response_model=schemas.CaseResponse)
def refer_from_api(
    case_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_active_user)
):
    case = db.query(models.Case).filter(models.Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
        
    if current_user.role in [models.RoleEnum.API_THERAPIST, models.RoleEnum.THERAPIST] and case.therapist_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to refer this case")
        
    # Unassign therapist and return to main waitlist marked as API referral
    case.status = models.CaseStatusEnum.WAITING
    case.therapist_id = None
    case.intake_source = "api"
    
    # Mark in process data
    process_data = db.query(models.CaseProcessData).filter(models.CaseProcessData.case_id == case_id).first()
    if not process_data:
        process_data = models.CaseProcessData(case_id=case_id, tuvo_intervencion_api=True, sesiones_api=1)
        db.add(process_data)
    else:
        process_data.tuvo_intervencion_api = True
        if not process_data.sesiones_api:
            process_data.sesiones_api = 1

    # Comunicar la información del perfil del alumno al resumen de la Lista de Espera
    if case.participant:
        p = case.participant
        extra_notes = []
        if process_data.impresion_diagnostica:
            extra_notes.append(f"**Impresión Dx API:** {process_data.impresion_diagnostica}")
        if process_data.sesiones_api:
            extra_notes.append(f"**Sesiones API:** {process_data.sesiones_api}")
        if process_data.intervencion_espora_comunitaria_cual:
            extra_notes.append(f"**Espora Comunitaria:** {process_data.intervencion_espora_comunitaria_cual}")
        base_summary = p.limesurvey_summary or ""
        if extra_notes:
            extra_str = " | ".join(extra_notes)
            if extra_str not in base_summary:
                base_summary = f"{base_summary} | {extra_str}".strip(" |")
        p.limesurvey_summary = base_summary
        meta = dict(p.metadata_json or {})
        meta["resumen_caso"] = base_summary
        meta["derivado_de_api"] = True
        p.metadata_json = meta
        
    db.commit()
    db.refresh(case)
    
    return case


@router.delete("/{case_id}")
def delete_case(
    case_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.require_role([
        models.RoleEnum.ADMIN,
        models.RoleEnum.GENERAL_COORDINATOR,
        models.RoleEnum.COORDINATOR
    ]))
):
    """
    Elimina un caso/expediente de alumno (tanto en Lista de Espera como asignado/activo/cerrado)
    junto con sus sesiones, citas, evaluaciones y datos de proceso.
    Si el participante no tiene otros casos registrados, también elimina el participante.
    """
    case = db.query(models.Case).filter(models.Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")

    if current_user.role == models.RoleEnum.COORDINATOR and case.site_id != current_user.site_id:
        raise HTTPException(status_code=403, detail="No puedes eliminar alumnos de otra sede.")

    participant_id = case.participant_id
    student_name = case.participant.full_name if case.participant else f"Caso #{case_id}"

    # 1. Delete appointments & appointment_topics linked to this case
    appt_ids = [a.id for a in db.query(models.Appointment.id).filter(models.Appointment.case_id == case_id).all()]
    if appt_ids:
        db.query(models.AppointmentTopic).filter(
            models.AppointmentTopic.appointment_id.in_(appt_ids)
        ).delete(synchronize_session=False)
        db.query(models.Appointment).filter(
            models.Appointment.id.in_(appt_ids)
        ).delete(synchronize_session=False)

    # 2. Delete form submissions (and their values/attachments) linked to this case or its sessions
    sess_ids = [s.id for s in db.query(models.Session.id).filter(models.Session.case_id == case_id).all()]
    sub_query = db.query(models.FormSubmission).filter(models.FormSubmission.case_id == case_id)
    subs = sub_query.all()
    if sess_ids:
        sess_subs = db.query(models.FormSubmission).filter(models.FormSubmission.session_id.in_(sess_ids)).all()
        seen_sub_ids = {s.id for s in subs}
        for ss in sess_subs:
            if ss.id not in seen_sub_ids:
                subs.append(ss)
    for sub in subs:
        db.delete(sub)

    # 3. Delete sessions and process data
    db.query(models.Session).filter(models.Session.case_id == case_id).delete(synchronize_session=False)
    db.query(models.CaseProcessData).filter(models.CaseProcessData.case_id == case_id).delete(synchronize_session=False)

    # 4. Delete the case itself
    db.delete(case)
    db.flush()

    # 5. If the participant has no other remaining cases, also clean up participant + any participant-only submissions
    if participant_id:
        other_cases = db.query(models.Case).filter(models.Case.participant_id == participant_id).count()
        if other_cases == 0:
            p_subs = db.query(models.FormSubmission).filter(models.FormSubmission.participant_id == participant_id).all()
            for ps in p_subs:
                db.delete(ps)
            part = db.query(models.Participant).filter(models.Participant.id == participant_id).first()
            if part:
                db.delete(part)

    db.commit()
    return {"status": "deleted", "case_id": case_id, "student_name": student_name}

