"""Doctor availability, schedule management, and dynamic slot generation domain service."""
from datetime import datetime, date, time, timedelta, timezone
from typing import List, Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.models.doctor import DoctorProfile, DoctorApprovalStatus
from app.models.availability import DoctorAvailability, DoctorUnavailableDate
from app.models.appointment import Appointment, AppointmentStatus
from app.models.user import User, UserRole
from app.schemas.availability import (
    DAYS_OF_WEEK,
    DoctorAvailabilityCreate,
    DoctorAvailabilityUpdate,
    DoctorUnavailableDateCreate,
    DoctorAvailableSlotsResponse,
    DoctorSlotDetail,
    DoctorCalendarDay,
    DoctorAvailabilityCalendarResponse,
)


class AvailabilityService:
    """Encapsulated business logic for doctor weekly schedules and dynamic appointment slot calculation."""

    @staticmethod
    def create_availability(
        db: Session,
        doctor_user: User,
        avail_in: DoctorAvailabilityCreate,
    ) -> DoctorAvailability:
        """Create a new weekly availability rule for the authenticated doctor."""
        doctor_profile = (
            db.query(DoctorProfile)
            .filter(DoctorProfile.user_id == doctor_user.id)
            .first()
        )
        if not doctor_profile:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Doctor profile not found.",
            )

        # Check for overlapping window for the same day
        existing = (
            db.query(DoctorAvailability)
            .filter(
                DoctorAvailability.doctor_id == doctor_profile.id,
                DoctorAvailability.day_of_week == avail_in.day_of_week,
                DoctorAvailability.is_active == True,
            )
            .all()
        )
        for rule in existing:
            if avail_in.start_time < rule.end_time and avail_in.end_time > rule.start_time:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Availability window overlaps with an existing schedule ({rule.start_time.strftime('%H:%M')} - {rule.end_time.strftime('%H:%M')}).",
                )

        availability = DoctorAvailability(
            doctor_id=doctor_profile.id,
            day_of_week=avail_in.day_of_week,
            start_time=avail_in.start_time,
            end_time=avail_in.end_time,
            slot_duration_minutes=avail_in.slot_duration_minutes,
            is_active=avail_in.is_active,
        )
        db.add(availability)
        db.commit()
        db.refresh(availability)
        return availability

    @staticmethod
    def get_my_availability(db: Session, doctor_user: User) -> List[DoctorAvailability]:
        """Retrieve all availability schedules configured by the authenticated doctor."""
        doctor_profile = (
            db.query(DoctorProfile)
            .filter(DoctorProfile.user_id == doctor_user.id)
            .first()
        )
        if not doctor_profile:
            return []

        return (
            db.query(DoctorAvailability)
            .filter(DoctorAvailability.doctor_id == doctor_profile.id)
            .order_by(DoctorAvailability.day_of_week.asc(), DoctorAvailability.start_time.asc())
            .all()
        )

    @staticmethod
    def update_availability(
        db: Session,
        availability_id: int,
        doctor_user: User,
        update_in: DoctorAvailabilityUpdate,
    ) -> DoctorAvailability:
        """Update an existing availability schedule rule with ownership enforcement."""
        availability = (
            db.query(DoctorAvailability)
            .options(joinedload(DoctorAvailability.doctor))
            .filter(DoctorAvailability.id == availability_id)
            .first()
        )
        if not availability:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Availability schedule #{availability_id} not found.",
            )

        # RBAC ownership check
        if doctor_user.role != UserRole.ADMIN:
            if not availability.doctor or availability.doctor.user_id != doctor_user.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You are not authorized to modify this availability schedule.",
                )

        update_dict = update_in.model_dump(exclude_unset=True)
        for key, val in update_dict.items():
            setattr(availability, key, val)

        db.commit()
        db.refresh(availability)
        return availability

    @staticmethod
    def delete_availability(
        db: Session,
        availability_id: int,
        doctor_user: User,
    ) -> bool:
        """Remove a weekly availability schedule rule with ownership enforcement."""
        availability = (
            db.query(DoctorAvailability)
            .options(joinedload(DoctorAvailability.doctor))
            .filter(DoctorAvailability.id == availability_id)
            .first()
        )
        if not availability:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Availability schedule #{availability_id} not found.",
            )

        if doctor_user.role != UserRole.ADMIN:
            if not availability.doctor or availability.doctor.user_id != doctor_user.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You are not authorized to delete this availability schedule.",
                )

        db.delete(availability)
        db.commit()
        return True

    @staticmethod
    def add_unavailable_date(
        db: Session,
        doctor_user: User,
        date_in: DoctorUnavailableDateCreate,
    ) -> DoctorUnavailableDate:
        """Mark a specific calendar date as unavailable for the authenticated doctor."""
        doctor_profile = (
            db.query(DoctorProfile)
            .filter(DoctorProfile.user_id == doctor_user.id)
            .first()
        )
        if not doctor_profile:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Doctor profile not found.",
            )

        existing = (
            db.query(DoctorUnavailableDate)
            .filter(
                DoctorUnavailableDate.doctor_id == doctor_profile.id,
                DoctorUnavailableDate.unavailable_date == date_in.unavailable_date,
            )
            .first()
        )
        if existing:
            existing.reason = date_in.reason
            db.commit()
            db.refresh(existing)
            return existing

        unavailable = DoctorUnavailableDate(
            doctor_id=doctor_profile.id,
            unavailable_date=date_in.unavailable_date,
            reason=date_in.reason,
        )
        db.add(unavailable)
        db.commit()
        db.refresh(unavailable)
        return unavailable

    @staticmethod
    def get_my_unavailable_dates(
        db: Session,
        doctor_user: User,
    ) -> List[DoctorUnavailableDate]:
        """Retrieve all unavailable/absence dates recorded by the authenticated doctor."""
        doctor_profile = (
            db.query(DoctorProfile)
            .filter(DoctorProfile.user_id == doctor_user.id)
            .first()
        )
        if not doctor_profile:
            return []

        return (
            db.query(DoctorUnavailableDate)
            .filter(DoctorUnavailableDate.doctor_id == doctor_profile.id)
            .order_by(DoctorUnavailableDate.unavailable_date.asc())
            .all()
        )

    @staticmethod
    def delete_unavailable_date(
        db: Session,
        unavailable_id: int,
        doctor_user: User,
    ) -> bool:
        """Remove an unavailable date entry with ownership enforcement."""
        entry = (
            db.query(DoctorUnavailableDate)
            .options(joinedload(DoctorUnavailableDate.doctor))
            .filter(DoctorUnavailableDate.id == unavailable_id)
            .first()
        )
        if not entry:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Unavailable date entry #{unavailable_id} not found.",
            )

        if doctor_user.role != UserRole.ADMIN:
            if not entry.doctor or entry.doctor.user_id != doctor_user.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You are not authorized to delete this unavailable date entry.",
                )

        db.delete(entry)
        db.commit()
        return True

    @staticmethod
    def _compute_day_slots(
        schedules: List[DoctorAvailability],
        existing_appointments: List[Appointment],
        query_date: date,
        today: date,
        now_local: datetime,
    ):
        """Compute available and booked slot details for a single date."""
        available_slots: List[str] = []
        booked_slots: List[str] = []
        slot_details: List[DoctorSlotDetail] = []
        seen_times = set()
        default_duration = schedules[0].slot_duration_minutes if schedules else 30

        for sched in schedules:
            duration = sched.slot_duration_minutes
            curr_dt = datetime.combine(query_date, sched.start_time)
            end_dt = datetime.combine(query_date, sched.end_time)

            while curr_dt + timedelta(minutes=duration) <= end_dt:
                slot_start = curr_dt
                slot_end = curr_dt + timedelta(minutes=duration)
                slot_str = slot_start.strftime("%H:%M")

                # If query_date is today, skip slots in the past
                if query_date == today and slot_start <= now_local:
                    curr_dt += timedelta(minutes=duration)
                    continue

                if slot_str in seen_times:
                    curr_dt += timedelta(minutes=duration)
                    continue
                seen_times.add(slot_str)

                is_overlap = False
                for app in existing_appointments:
                    app_start = app.scheduled_start.replace(tzinfo=None)
                    app_end = app.scheduled_end.replace(tzinfo=None)
                    if slot_start < app_end and slot_end > app_start:
                        is_overlap = True
                        break

                if is_overlap:
                    booked_slots.append(slot_str)
                    slot_details.append(
                        DoctorSlotDetail(
                            time=slot_str,
                            end_time=slot_end.strftime("%H:%M"),
                            duration_minutes=duration,
                            status="BOOKED",
                            booked=True,
                            message="This time slot is already booked for another patient.",
                        )
                    )
                else:
                    available_slots.append(slot_str)
                    slot_details.append(
                        DoctorSlotDetail(
                            time=slot_str,
                            end_time=slot_end.strftime("%H:%M"),
                            duration_minutes=duration,
                            status="AVAILABLE",
                            booked=False,
                        )
                    )

                curr_dt += timedelta(minutes=duration)

        available_slots.sort()
        booked_slots.sort()
        slot_details.sort(key=lambda item: item.time)
        windows = [
            f"{s.start_time.strftime('%H:%M')} - {s.end_time.strftime('%H:%M')} ({s.slot_duration_minutes}m)"
            for s in schedules
        ]
        return default_duration, available_slots, booked_slots, slot_details, windows

    @staticmethod
    def get_available_slots(
        db: Session,
        doctor_id: int,
        query_date: date,
    ) -> DoctorAvailableSlotsResponse:
        """
        Dynamically calculate valid, unbooked and booked appointment time slots for a doctor on a specific date.
        Excludes from `available_slots`:
        1. Past dates
        2. Times earlier than current time if querying today
        3. Calendar dates flagged in doctor_unavailable_dates
        4. Overlapping active (PENDING, CONFIRMED) appointments (returned in `booked_slots` and `slots`)
        """
        doctor = (
            db.query(DoctorProfile)
            .filter(DoctorProfile.id == doctor_id)
            .first()
        )
        if not doctor:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Doctor #{doctor_id} not found.",
            )

        if doctor.approval_status != DoctorApprovalStatus.APPROVED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Consultation slots are only available for verified and approved medical practitioners.",
            )

        day_name = DAYS_OF_WEEK[query_date.weekday()]
        has_any_schedule = (
            db.query(DoctorAvailability.id)
            .filter(
                DoctorAvailability.doctor_id == doctor_id,
                DoctorAvailability.is_active == True,
            )
            .first()
            is not None
        )

        today = date.today()
        # If in the past, return empty slots
        if query_date < today:
            return DoctorAvailableSlotsResponse(
                doctor_id=doctor_id,
                date=query_date,
                day_name=day_name,
                slot_duration_minutes=30,
                available_slots=[],
                booked_slots=[],
                slots=[],
                windows=[],
                has_schedule_configured=has_any_schedule,
            )

        # Check if doctor marked this date as unavailable (leave, holiday)
        unavailable_entry = (
            db.query(DoctorUnavailableDate)
            .filter(
                DoctorUnavailableDate.doctor_id == doctor_id,
                DoctorUnavailableDate.unavailable_date == query_date,
            )
            .first()
        )
        if unavailable_entry:
            return DoctorAvailableSlotsResponse(
                doctor_id=doctor_id,
                date=query_date,
                day_name=day_name,
                slot_duration_minutes=30,
                available_slots=[],
                booked_slots=[],
                slots=[],
                windows=[],
                is_unavailable_date=True,
                unavailable_reason=unavailable_entry.reason or "Doctor marked this date as unavailable",
                has_schedule_configured=has_any_schedule,
            )

        # Determine day of week (0 = Monday, 6 = Sunday)
        day_of_week = query_date.weekday()

        # Fetch active schedules for this day of week
        schedules = (
            db.query(DoctorAvailability)
            .filter(
                DoctorAvailability.doctor_id == doctor_id,
                DoctorAvailability.day_of_week == day_of_week,
                DoctorAvailability.is_active == True,
            )
            .order_by(DoctorAvailability.start_time.asc())
            .all()
        )

        if not schedules:
            return DoctorAvailableSlotsResponse(
                doctor_id=doctor_id,
                date=query_date,
                day_name=day_name,
                slot_duration_minutes=30,
                available_slots=[],
                booked_slots=[],
                slots=[],
                windows=[],
                has_schedule_configured=has_any_schedule,
            )

        # Fetch all booked / pending appointments for this doctor on query_date
        day_start = datetime.combine(query_date, time.min)
        day_end = datetime.combine(query_date, time.max)

        existing_appointments = (
            db.query(Appointment)
            .filter(
                Appointment.doctor_id == doctor_id,
                Appointment.status.in_([AppointmentStatus.PENDING, AppointmentStatus.CONFIRMED]),
                Appointment.scheduled_start >= day_start,
                Appointment.scheduled_start <= day_end,
            )
            .all()
        )

        now_local = datetime.now()
        default_duration, available_slots, booked_slots, slot_details, windows = AvailabilityService._compute_day_slots(
            schedules=schedules,
            existing_appointments=existing_appointments,
            query_date=query_date,
            today=today,
            now_local=now_local,
        )

        return DoctorAvailableSlotsResponse(
            doctor_id=doctor_id,
            date=query_date,
            day_name=day_name,
            slot_duration_minutes=default_duration,
            available_slots=available_slots,
            booked_slots=booked_slots,
            slots=slot_details,
            windows=windows,
            has_schedule_configured=has_any_schedule,
        )

    @staticmethod
    def get_availability_calendar(
        db: Session,
        doctor_id: int,
        start_date: Optional[date] = None,
        days: int = 21,
        *,
        require_approved: bool = True,
    ) -> DoctorAvailabilityCalendarResponse:
        """Build a multi-day calendar schedule showing working hours, leaves, available slots, and booked slots."""
        doctor = db.query(DoctorProfile).filter(DoctorProfile.id == doctor_id).first()
        if not doctor:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Doctor #{doctor_id} not found.",
            )
        if require_approved and doctor.approval_status != DoctorApprovalStatus.APPROVED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Consultation calendar is only available for verified and approved medical practitioners.",
            )

        today = date.today()
        eff_start = start_date or today
        eff_days = max(1, min(days, 60))
        eff_end = eff_start + timedelta(days=eff_days - 1)

        all_schedules = (
            db.query(DoctorAvailability)
            .filter(
                DoctorAvailability.doctor_id == doctor_id,
                DoctorAvailability.is_active == True,
            )
            .order_by(DoctorAvailability.day_of_week.asc(), DoctorAvailability.start_time.asc())
            .all()
        )
        schedules_by_day = {}
        for sched in all_schedules:
            schedules_by_day.setdefault(sched.day_of_week, []).append(sched)

        unavailable_rows = (
            db.query(DoctorUnavailableDate)
            .filter(
                DoctorUnavailableDate.doctor_id == doctor_id,
                DoctorUnavailableDate.unavailable_date >= eff_start,
                DoctorUnavailableDate.unavailable_date <= eff_end,
            )
            .all()
        )
        unavailable_by_date = {row.unavailable_date: row for row in unavailable_rows}

        range_start_dt = datetime.combine(eff_start, time.min)
        range_end_dt = datetime.combine(eff_end, time.max)
        appointments = (
            db.query(Appointment)
            .filter(
                Appointment.doctor_id == doctor_id,
                Appointment.status.in_([AppointmentStatus.PENDING, AppointmentStatus.CONFIRMED]),
                Appointment.scheduled_start >= range_start_dt,
                Appointment.scheduled_start <= range_end_dt,
            )
            .all()
        )
        appts_by_date = {}
        for appt in appointments:
            appts_by_date.setdefault(appt.scheduled_start.date(), []).append(appt)

        now_local = datetime.now()
        calendar_days: List[DoctorCalendarDay] = []

        for offset in range(eff_days):
            cur_date = eff_start + timedelta(days=offset)
            dow = cur_date.weekday()
            day_name = DAYS_OF_WEEK[dow]
            day_schedules = schedules_by_day.get(dow, [])
            unavail = unavailable_by_date.get(cur_date)

            if cur_date < today or unavail is not None or not day_schedules:
                windows = [
                    f"{s.start_time.strftime('%H:%M')} - {s.end_time.strftime('%H:%M')} ({s.slot_duration_minutes}m)"
                    for s in day_schedules
                ] if day_schedules else []
                calendar_days.append(
                    DoctorCalendarDay(
                        date=cur_date,
                        day_of_week=dow,
                        day_name=day_name,
                        is_working_day=bool(day_schedules) and unavail is None and cur_date >= today,
                        is_unavailable_date=unavail is not None,
                        unavailable_reason=(unavail.reason or "Unavailable / Leave") if unavail else None,
                        windows=windows,
                        slot_duration_minutes=day_schedules[0].slot_duration_minutes if day_schedules else 30,
                        available_slots=[],
                        booked_slots=[],
                        slots=[],
                        available_count=0,
                        booked_count=0,
                    )
                )
                continue

            default_duration, avail_slots, booked_slots, slot_details, windows = AvailabilityService._compute_day_slots(
                schedules=day_schedules,
                existing_appointments=appts_by_date.get(cur_date, []),
                query_date=cur_date,
                today=today,
                now_local=now_local,
            )
            calendar_days.append(
                DoctorCalendarDay(
                    date=cur_date,
                    day_of_week=dow,
                    day_name=day_name,
                    is_working_day=True,
                    is_unavailable_date=False,
                    windows=windows,
                    slot_duration_minutes=default_duration,
                    available_slots=avail_slots,
                    booked_slots=booked_slots,
                    slots=slot_details,
                    available_count=len(avail_slots),
                    booked_count=len(booked_slots),
                )
            )

        return DoctorAvailabilityCalendarResponse(
            doctor_id=doctor_id,
            start_date=eff_start,
            days=eff_days,
            weekly_schedule=all_schedules,
            calendar_days=calendar_days,
        )

    @staticmethod
    def get_my_availability_calendar(
        db: Session,
        doctor_user: User,
        start_date: Optional[date] = None,
        days: int = 21,
    ) -> DoctorAvailabilityCalendarResponse:
        """Retrieve multi-day calendar schedule for the authenticated doctor."""
        doctor_profile = (
            db.query(DoctorProfile)
            .filter(DoctorProfile.user_id == doctor_user.id)
            .first()
        )
        if not doctor_profile:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Doctor profile not found.",
            )
        return AvailabilityService.get_availability_calendar(
            db=db,
            doctor_id=doctor_profile.id,
            start_date=start_date,
            days=days,
            require_approved=False,
        )


availability_service = AvailabilityService()
