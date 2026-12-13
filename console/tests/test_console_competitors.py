from unittest.mock import patch

from django.urls import reverse

from core.models import ApplicationState
from dancecomp.models import Competitor

from .base import ConsoleViewBase


class ConsoleCompetitorViewsTests(ConsoleViewBase):
    def setUp(self):
        super().setUp()
        self.competitor = Competitor.objects.create(
            event=self.event,
            email="competitor@example.com",
            legal_name="Legal Name",
            fan_name="Fan Name",
            competitor_name="Comp",
            phone_number="555-0106",
            twitter_handle="handle",
            telegram_handle="telegram",
            competitor_state=ApplicationState.STATE_NEW,
        )

    def test_competitors_list_view_renders(self):
        response = self.client.get(reverse("console:competitors"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "console-competitors-list.html")
        self.assertIn(self.competitor, response.context["new_competitors"])

    def test_competitors_list_view_filters_by_selected_previous_event(self):
        previous_event = self.create_previous_event()
        previous_competitor = Competitor.objects.create(
            event=previous_event,
            email="previous-competitor@example.com",
            legal_name="Previous Legal Name",
            fan_name="Previous Fan Name",
            competitor_name="Previous Comp",
            phone_number="555-1006",
            twitter_handle="previous-handle",
            telegram_handle="previous-telegram",
            competitor_state=ApplicationState.STATE_NEW,
        )

        response = self.client.get(
            reverse("console:competitors"),
            data={"event_id": previous_event.id},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["event_id"], previous_event.id)
        self.assertIn(previous_event, response.context["prev_events"])
        self.assertIn(previous_competitor, response.context["new_competitors"])
        self.assertNotIn(self.competitor, response.context["new_competitors"])

    def test_competitor_detail_view_renders(self):
        response = self.client.get(
            reverse("console:competitor-detail", args=[self.competitor.id])
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "console-competitor-detail.html")
        self.assertEqual(response.context["competitor"], self.competitor)

    def test_competitor_detail_missing_record_returns_404(self):
        response = self.client.get(
            reverse("console:competitor-detail", args=[self.competitor.id + 9999])
        )

        self.assertEqual(response.status_code, 404)

    @patch("console.views.competitors.send_paw_email_new")
    def test_competitor_accept_updates_state(self, mock_send):
        response = self.client.get(
            reverse("console:competitor-accept", args=[self.competitor.id])
        )

        self.assertEqual(response.status_code, 302)
        self.competitor.refresh_from_db()
        self.assertEqual(self.competitor.competitor_state, ApplicationState.STATE_ACCEPTED)
        mock_send.assert_called_once()

    @patch("console.views.competitors.send_paw_email_new", side_effect=RuntimeError("email service unavailable"))
    def test_competitor_accept_email_failure_propagates_after_state_change(self, mock_send):
        with self.assertRaisesMessage(RuntimeError, "email service unavailable"):
            self.client.get(reverse("console:competitor-accept", args=[self.competitor.id]))

        self.competitor.refresh_from_db()
        self.assertEqual(self.competitor.competitor_state, ApplicationState.STATE_ACCEPTED)
        mock_send.assert_called_once()

    def test_competitor_accept_missing_record_returns_404(self):
        response = self.client.get(
            reverse("console:competitor-accept", args=[self.competitor.id + 9999])
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(Competitor.objects.count(), 1)

    @patch("console.views.competitors.send_paw_email_new")
    def test_competitor_decline_updates_state(self, mock_send):
        response = self.client.get(
            reverse("console:competitor-decline", args=[self.competitor.id])
        )

        self.assertEqual(response.status_code, 302)
        self.competitor.refresh_from_db()
        self.assertEqual(self.competitor.competitor_state, ApplicationState.STATE_DENIED)
        mock_send.assert_called_once()

    @patch("console.views.competitors.send_paw_email_new", side_effect=RuntimeError("email service unavailable"))
    def test_competitor_decline_email_failure_propagates_after_state_change(self, mock_send):
        with self.assertRaisesMessage(RuntimeError, "email service unavailable"):
            self.client.get(reverse("console:competitor-decline", args=[self.competitor.id]))

        self.competitor.refresh_from_db()
        self.assertEqual(self.competitor.competitor_state, ApplicationState.STATE_DENIED)
        mock_send.assert_called_once()

    def test_competitor_delete_updates_state(self):
        response = self.client.get(
            reverse("console:competitor-delete", args=[self.competitor.id])
        )

        self.assertEqual(response.status_code, 302)
        self.competitor.refresh_from_db()
        self.assertEqual(self.competitor.competitor_state, ApplicationState.STATE_DELETED)
