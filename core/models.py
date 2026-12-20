import datetime
from django.db import models

def get_current_event(canBeNone=False):
    if canBeNone:
        return Event.objects.filter(event_end__gte=datetime.date.today()).order_by('event_end').first()
    return Event.objects.order_by('-event_end').first()

# Create your models here.
class ApplicationState(models.TextChoices):
    STATE_NEW = "STATE_NEW", "New"
    STATE_ACCEPTED = "STATE_ACCEPTED", "Accepted"
    STATE_ASSIGNED = "STATE_ASSIGNED", "Assigned"
    STATE_CANCELED = "STATE_CANCELED", "Canceled"
    STATE_WAITLIST = "STATE_WAITLIST", "Waitlisted"
    STATE_DENIED = "STATE_DENIED", "Denied"
    STATE_DELETED = "STATE_DELETED", "Deleted"
    STATE_OLD = "STATE_OLD", "Migrated Data"

class RoomType(models.TextChoices):
    ROOM_PANELS = "ROOM_PANELS", "Panel Space"

class DaysAvailable(models.Model):
    key = models.CharField(max_length=10, primary_key=True)
    name = models.CharField(max_length=50)
    order = models.IntegerField(default=0)
    deleted = models.BooleanField(default=False)
    available_scheduling = models.BooleanField(default=False)
    available_party = models.BooleanField(default=False)
    party_only = models.BooleanField(default=False)

    def __str__(self):
        return self.name

class Department(models.Model):
    department_name = models.CharField(max_length=100)
    description = models.CharField(max_length=200)
    order = models.IntegerField(default=0)
    deleted = models.BooleanField(default=False)

    def __str__(self):
        return self.department_name

class Event(models.Model):
    event_name = models.CharField(max_length=200)
    event_start = models.DateField()
    event_end = models.DateField()
    max_merchants = models.IntegerField(default=0)
    max_party_rooms = models.IntegerField(default=0)
    submissions_end = models.DateField()
    module_panels_enabled = models.BooleanField(default=False)
    module_panels_start_date = models.DateField(default=None, null=True, blank=True)
    module_merchants_enabled = models.BooleanField(default=False)
    module_merchants_start_date = models.DateField(default=None, null=True, blank=True)
    module_performers_enabled = models.BooleanField(default=False)
    module_performers_start_date = models.DateField(default=None, null=True, blank=True)
    module_partyfloor_enabled = models.BooleanField(default=False)
    module_partyfloor_start_date = models.DateField(default=None, null=True, blank=True)
    module_competitors_enabled = models.BooleanField(default=False)
    module_competitors_start_date = models.DateField(default=None, null=True, blank=True)
    module_volunteers_enabled = models.BooleanField(default=False)
    module_volunteers_start_date = models.DateField(default=None, null=True, blank=True)
    voucher_performers = models.CharField(max_length=20, default="")
    voucher_volunteer = models.CharField(max_length=20, default="")

    def is_submissions_closed(self):
        return self.submissions_end < datetime.date.today()

    def is_volunteers_open(self):
        if not self.module_volunteers_start_date:
            return False
        return datetime.date.today() >= self.module_volunteers_start_date

    def is_panels_open(self):
            if not self.module_panels_start_date:
                return False
            return datetime.date.today() >= self.module_panels_start_date

    def is_merchants_open(self):
        if not self.module_merchants_start_date:
            return False
        return datetime.date.today() >= self.module_merchants_start_date

    def is_performers_open(self):
        if not self.module_performers_start_date:
            return False
        return datetime.date.today() >= self.module_performers_start_date

    def is_partyfloor_open(self):
        if not self.module_partyfloor_start_date:
            return False
        return datetime.date.today() >= self.module_partyfloor_start_date

    def is_partyfloor_open(self):
        if not self.module_partyfloor_start_date:
            return False
        return datetime.date.today() >= self.module_partyfloor_start_date

    def is_competitors_open(self):
        if not self.module_competitors_start_date:
            return False
        return datetime.date.today() >= self.module_competitors_start_date

    def __str__(self):
        return self.event_name

class SchedulingConfig(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE)
    day_available = models.ForeignKey(DaysAvailable, on_delete=models.CASCADE)
    deleted = models.BooleanField(default=False)
    panels_start = models.DateTimeField()
    panels_end = models.DateTimeField()
    performers_start = models.DateTimeField()
    performers_end = models.DateTimeField()

class EventRoom(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE)
    room_name = models.CharField(max_length=100)
    room_type = models.CharField(max_length=20, choices=RoomType, default=RoomType.ROOM_PANELS)
    deleted = models.BooleanField(default=False)

    def __str__(self):
        return self.room_name
    