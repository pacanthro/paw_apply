from datetime import timedelta
from unittest.mock import patch

from django.urls import reverse
from django.utils import timezone

from core.models import ApplicationState, SchedulingConfig
from performers.models import Performer

from .base import ConsoleViewBase


class ConsolePerformerViewsTests(ConsoleViewBase):
    def setUp(self):
        super().setUp()
        self.performer_start = timezone.now().replace(minute=0, second=0, microsecond=0)
        SchedulingConfig.objects.create(
            event=self.event,
            day_available=self.day,
            panels_start=self.performer_start,
            panels_end=self.performer_start + timedelta(hours=2),
            performers_start=self.performer_start,
            performers_end=self.performer_start + timedelta(hours=3),
        )
        self.performer = Performer.objects.create(
            event=self.event,
            email="performer@example.com",
            legal_name="Legal Name",
            fan_name="Fan Name",
            phone_number="555-0103",
            twitter_handle="handle",
            telegram_handle="telegram",
            biography="Bio",
            dj_history="History",
            set_link="https://example.com/set",
            performer_state=ApplicationState.STATE_NEW,
        )

    def test_performers_list_view_renders(self):
        response = self.client.get(reverse("console:performers"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "console-performers-list.html")
        self.assertIn(self.performer, response.context["performers"])

    def test_performers_list_view_filters_by_selected_previous_event(self):
        previous_event = self.create_previous_event()
        previous_performer = Performer.objects.create(
            event=previous_event,
            email="previous-performer@example.com",
            legal_name="Previous Legal Name",
            fan_name="Previous Fan Name",
            phone_number="555-1003",
            twitter_handle="previous-handle",
            telegram_handle="previous-telegram",
            biography="Previous Bio",
            dj_history="Previous History",
            set_link="https://example.com/previous-set",
            performer_state=ApplicationState.STATE_NEW,
        )

        response = self.client.get(
            reverse("console:performers"),
            data={"event_id": previous_event.id},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["event_id"], previous_event.id)
        self.assertIn(previous_event, response.context["prev_events"])
        self.assertIn(previous_performer, response.context["performers"])
        self.assertNotIn(self.performer, response.context["performers"])

    def test_performer_detail_view_renders(self):
        response = self.client.get(
            reverse("console:performer-detail", args=[self.performer.id])
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "console-performer-detail.html")
        self.assertEqual(response.context["performer"], self.performer)

    def test_performer_detail_missing_record_returns_404(self):
        response = self.client.get(
            reverse("console:performer-detail", args=[self.performer.id + 9999])
        )

        self.assertEqual(response.status_code, 404)

    @patch("console.views.performers.send_paw_email_new")
    def test_performer_accept_updates_state(self, mock_send):
        response = self.client.get(
            reverse("console:performer-accept", args=[self.performer.id])
        )

        self.assertEqual(response.status_code, 302)
        self.performer.refresh_from_db()
        self.assertEqual(self.performer.performer_state, ApplicationState.STATE_ACCEPTED)
        mock_send.assert_called_once()

    @patch("console.views.performers.send_paw_email_new", side_effect=RuntimeError("email service unavailable"))
    def test_performer_accept_email_failure_propagates_after_state_change(self, mock_send):
        with self.assertRaisesMessage(RuntimeError, "email service unavailable"):
            self.client.get(reverse("console:performer-accept", args=[self.performer.id]))

        self.performer.refresh_from_db()
        self.assertEqual(self.performer.performer_state, ApplicationState.STATE_ACCEPTED)
        mock_send.assert_called_once()

    def test_performer_accept_missing_record_returns_404(self):
        response = self.client.get(
            reverse("console:performer-accept", args=[self.performer.id + 9999])
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(Performer.objects.count(), 1)

    @patch("console.views.performers.send_paw_email_new")
    def test_performer_waitlist_updates_state(self, mock_send):
        response = self.client.get(
            reverse("console:performer-waitlist", args=[self.performer.id])
        )

        self.assertEqual(response.status_code, 302)
        self.performer.refresh_from_db()
        self.assertEqual(self.performer.performer_state, ApplicationState.STATE_WAITLIST)
        mock_send.assert_called_once()

    @patch("console.views.performers.send_paw_email_new")
    def test_performer_decline_updates_state(self, mock_send):
        response = self.client.get(
            reverse("console:performer-decline", args=[self.performer.id])
        )

        self.assertEqual(response.status_code, 302)
        self.performer.refresh_from_db()
        self.assertEqual(self.performer.performer_state, ApplicationState.STATE_DENIED)
        mock_send.assert_called_once()

    def test_performer_delete_updates_state(self):
        response = self.client.get(
            reverse("console:performer-delete", args=[self.performer.id])
        )

        self.assertEqual(response.status_code, 302)
        self.performer.refresh_from_db()
        self.assertEqual(self.performer.performer_state, ApplicationState.STATE_DELETED)

    def test_performer_schedule_view_renders(self):
        response = self.client.get(reverse("console:performer-schedule"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "console-performers-schedule.html")
        self.assertIn("items", response.context)
        self.assertIn("performers", response.context)

    def test_performer_assign_two_step_flow(self):
        response = self.client.post(
            reverse("console:performer-assign", args=[self.performer.id]),
            data={"scheduled_day": self.day.pk},
        )

        self.assertEqual(response.status_code, 200)
        self.performer.refresh_from_db()
        self.assertEqual(self.performer.scheduled_day, self.day)
        self.assertIn("scheduled_time", response.context["form"].fields)

        slot_time = timezone.localtime(self.performer_start)
        slot_value = slot_time.strftime("%Y-%m-%dT%H:%M:%S%z")

        with patch("console.views.performers.send_paw_email_new") as mock_send:
            response = self.client.post(
                reverse("console:performer-assign", args=[self.performer.id]),
                data={"scheduled_time": slot_value},
            )

        self.assertEqual(response.status_code, 302)
        self.performer.refresh_from_db()
        self.assertEqual(self.performer.performer_state, ApplicationState.STATE_ASSIGNED)
        self.assertEqual(response["Location"], reverse("console:performer-schedule"))
        mock_send.assert_called_once()

    def test_performer_assign_rejects_unavailable_day(self):
        unavailable_day = self.day
        unavailable_day.available_scheduling = False
        unavailable_day.save(update_fields=["available_scheduling"])

        response = self.client.post(
            reverse("console:performer-assign", args=[self.performer.id]),
            data={"scheduled_day": unavailable_day.pk},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("scheduled_day", response.context["form"].errors)
        self.performer.refresh_from_db()
        self.assertIsNone(self.performer.scheduled_day)
        self.assertEqual(self.performer.performer_state, ApplicationState.STATE_NEW)

    @patch("console.views.performers.send_paw_email_new")
    def test_performer_assign_rejects_unlisted_time(self, mock_send):
        self.client.post(
            reverse("console:performer-assign", args=[self.performer.id]),
            data={"scheduled_day": self.day.pk},
        )
        self.performer.refresh_from_db()

        response = self.client.post(
            reverse("console:performer-assign", args=[self.performer.id]),
            data={"scheduled_time": "2099-01-01T00:00:00+0000"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("scheduled_time", response.context["form"].errors)
        self.performer.refresh_from_db()
        self.assertEqual(self.performer.performer_state, ApplicationState.STATE_NEW)
        self.assertIsNone(self.performer.scheduled_time)
        mock_send.assert_not_called()

    @patch("console.views.performers.send_paw_email_new", side_effect=RuntimeError("email service unavailable"))
    def test_performer_assignment_email_failure_propagates_after_assignment(self, mock_send):
        self.client.post(
            reverse("console:performer-assign", args=[self.performer.id]),
            data={"scheduled_day": self.day.pk},
        )
        slot_time = timezone.localtime(self.performer_start).strftime("%Y-%m-%dT%H:%M:%S%z")

        with self.assertRaisesMessage(RuntimeError, "email service unavailable"):
            self.client.post(
                reverse("console:performer-assign", args=[self.performer.id]),
                data={"scheduled_time": slot_time},
            )

        self.performer.refresh_from_db()
        self.assertEqual(self.performer.performer_state, ApplicationState.STATE_ASSIGNED)
        self.assertIsNotNone(self.performer.scheduled_time)
        mock_send.assert_called_once()

    def test_performer_unschedule_uses_referer(self):
        self.performer.performer_state = ApplicationState.STATE_ASSIGNED
        self.performer.scheduled_day = self.day
        self.performer.scheduled_time = timezone.now()
        self.performer.save()

        response = self.client.get(
            reverse("console:performer-unassign", args=[self.performer.id]),
            HTTP_REFERER=reverse("console:performer-detail", args=[self.performer.id]),
        )

        self.assertEqual(response.status_code, 302)
        self.performer.refresh_from_db()
        self.assertEqual(self.performer.performer_state, ApplicationState.STATE_ACCEPTED)
        self.assertIsNone(self.performer.scheduled_time)
        self.assertEqual(
            response["Location"],
            reverse("console:performer-detail", args=[self.performer.id]),
        )
