from django.db import transaction
from django.utils import timezone

from core.models import Enrollment, Group


class EnrollmentError(Exception):
    pass


class NoSeats(EnrollmentError):
    message = "Свободных мест в группе нет."


class AlreadyEnrolled(EnrollmentError):
    message = "Вы уже записаны в эту группу."


def enroll(participant, group_id):
    with transaction.atomic():
        group = Group.objects.select_for_update().get(pk=group_id)
        if Enrollment.objects.filter(participant=participant, group=group,
                                     status=Enrollment.ACTIVE).exists():
            raise AlreadyEnrolled(AlreadyEnrolled.message)
        if group.seats_free <= 0:
            raise NoSeats(NoSeats.message)
        enrollment = Enrollment.objects.create(participant=participant, group=group)
        group.seats_free -= 1
        group.save(update_fields=["seats_free"])
        return enrollment


def cancel(enrollment_id, participant):
    with transaction.atomic():
        enrollment = Enrollment.objects.select_for_update().get(pk=enrollment_id, participant=participant)
        if enrollment.status != Enrollment.ACTIVE:
            return enrollment
        group = Group.objects.select_for_update().get(pk=enrollment.group_id)
        enrollment.status = Enrollment.CANCELLED
        enrollment.cancelled_at = timezone.now()
        enrollment.save(update_fields=["status", "cancelled_at"])
        group.seats_free += 1
        group.save(update_fields=["seats_free"])
        return enrollment
