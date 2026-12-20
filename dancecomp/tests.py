import datetime
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from core.models import ApplicationState, Event
from dancecomp.forms import CompetitorForm
from dancecomp.models import Competitor, CompetitorContent


class DanceCompViewsTests(TestCase):
    def setUp(self):
        today = datetime.date.today()
        self.event = Event.objects.create(
            event_name="PAWCon",
            event_start=today,
            event_end=today + datetime.timedelta(days=3),
            submissions_end=today + datetime.timedelta(days=1),
            max_merchants=0,
            max_party_rooms=0,
            module_panels_enabled=False,
            module_merchants_enabled=False,
            module_performers_enabled=False,
            module_partyfloor_enabled=False,
            module_competitors_enabled=True,
            module_competitors_start_date=today,
            voucher_performers="",
            voucher_volunteer="",
        )
        CompetitorContent.objects.create(
            card_title="Competitor Card",
            card_body="Card body",
            card_cta="Apply now",
            page_interstitial="Interstitial content",
            page_apply="Apply content",
            page_confirmation="Confirmation content",
            email_submit="Submit email content",
            email_accepted="Accepted email content",
            email_declined="Declined email content",
            email_waitlisted="Waitlisted email content",
        )

    def _valid_post_data(self):
        return {
            "email": "competitor@example.com",
            "legal_name": "Legal Name",
            "fan_name": "Fan Name",
            "competitor_name": "Stage Name",
            "phone_number": "555-123-4567",
            "twitter_handle": "",
            "telegram_handle": "",
            "music_url": "https://example.com/music",
            "is_group": False,
            "performer_two": "",
            "performer_three": "",
            "performer_four": "",
            "performer_five": "",
        }

    def test_new_invalid_fields_rerender_without_creating_or_emailing(self):
        data = self._valid_post_data()
        data["email"] = "not-an-email"
        data["music_url"] = "not-a-url"

        with patch("dancecomp.views.send_paw_email_new") as mock_send_email:
            response = self.client.post(reverse("dancecomp:new"), data=data)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "dancecomp-apply.html")
        self.assertIn("email", response.context["form"].errors)
        self.assertIn("music_url", response.context["form"].errors)
        self.assertEqual(Competitor.objects.count(), 0)
        mock_send_email.assert_not_called()

    @patch("dancecomp.views.send_paw_email_new", side_effect=RuntimeError("email service unavailable"))
    def test_new_email_failure_propagates_after_competitor_is_saved(self, mock_send_email):
        with self.assertRaisesMessage(RuntimeError, "email service unavailable"):
            self.client.post(reverse("dancecomp:new"), data=self._valid_post_data())

        self.assertEqual(Competitor.objects.count(), 1)
        mock_send_email.assert_called_once()

    def test_index_renders_with_event(self):
        response = self.client.get(reverse("dancecomp:index"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "dancecomp.html")
        self.assertEqual(response.context["event"], self.event)
        self.assertTrue(response.context["is_dancecomp"])

    def test_index_shows_module_start_date_before_opening(self):
        start_date = datetime.date.today() + datetime.timedelta(days=4)
        self.event.module_competitors_start_date = start_date
        self.event.save(update_fields=["module_competitors_start_date"])

        response = self.client.get(reverse("dancecomp:index"))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, reverse("dancecomp:apply"))
        self.assertContains(response, start_date.strftime("%b %d, %Y"))

    def test_index_hides_apply_button_when_submissions_closed(self):
        self.event.submissions_end = datetime.date.today() - datetime.timedelta(days=1)
        self.event.module_competitors_start_date = datetime.date.today() + datetime.timedelta(days=1)
        self.event.save(update_fields=["submissions_end", "module_competitors_start_date"])

        response = self.client.get(reverse("dancecomp:index"))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, reverse("dancecomp:apply"))

    def test_index_hides_module_when_disabled(self):
        self.event.module_competitors_enabled = False
        self.event.save(update_fields=["module_competitors_enabled"])

        response = self.client.get(reverse("dancecomp:index"))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, reverse("dancecomp:apply"))

    def test_apply_renders_form(self):
        response = self.client.get(reverse("dancecomp:apply"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "dancecomp-apply.html")
        self.assertIn("form", response.context)
        self.assertTrue(response.context["is_dancecomp"])

    def test_apply_hides_form_when_module_disabled(self):
        self.event.module_competitors_enabled = False
        self.event.save(update_fields=["module_competitors_enabled"])

        response = self.client.get(reverse("dancecomp:apply"))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "<form", html=False)

    def test_apply_redirects_before_module_start_date(self):
        self.event.module_competitors_start_date = datetime.date.today() + datetime.timedelta(days=1)
        self.event.save(update_fields=["module_competitors_start_date"])

        response = self.client.get(reverse("dancecomp:apply"))

        self.assertRedirects(response, reverse("dancecomp:index"))

    def test_confirm_renders(self):
        response = self.client.get(reverse("dancecomp:confirm"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "dancecomp-confirm.html")
        self.assertEqual(response.context["event"], self.event)
        self.assertTrue(response.context["is_dancecomp"])

    @patch("dancecomp.views.send_paw_email_new")
    def test_new_creates_competitor_and_redirects(self, mock_send_email):
        response = self.client.post(reverse("dancecomp:new"), data=self._valid_post_data())
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("dancecomp:confirm"))

        competitor = Competitor.objects.get(email="competitor@example.com")
        self.assertEqual(competitor.event, self.event)
        self.assertEqual(competitor.competitor_state, ApplicationState.STATE_NEW)
        mock_send_email.assert_called_once()

    @patch("dancecomp.views.send_paw_email_new")
    def test_new_invalid_rerenders_form(self, mock_send_email):
        data = self._valid_post_data()
        data.pop("email")
        response = self.client.post(reverse("dancecomp:new"), data=data)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "dancecomp-apply.html")
        self.assertEqual(Competitor.objects.count(), 0)
        mock_send_email.assert_not_called()


class CompetitorFormTests(TestCase):
    def _valid_form_data(self, **overrides):
        data = {
            "email": "competitor@example.com",
            "legal_name": "Legal Name",
            "fan_name": "Fan Name",
            "competitor_name": "Stage Name",
            "phone_number": "555-123-4567",
            "twitter_handle": "",
            "telegram_handle": "",
            "music_url": "https://example.com/music",
            "is_group": False,
            "performer_two": "",
            "performer_three": "",
            "performer_four": "",
            "performer_five": "",
        }
        data.update(overrides)
        return data

    def test_optional_fields_are_not_required(self):
        form = CompetitorForm(data=self._valid_form_data())
        self.assertTrue(form.is_valid())

    def test_form_rejects_malformed_email(self):
        form = CompetitorForm(data=self._valid_form_data(email="invalid-email"))

        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)

    def test_form_rejects_invalid_music_url(self):
        form = CompetitorForm(data=self._valid_form_data(music_url="not-a-url"))

        self.assertFalse(form.is_valid())
        self.assertIn("music_url", form.errors)

    def test_form_reports_missing_required_fields(self):
        data = self._valid_form_data()
        for field in ("email", "legal_name", "fan_name", "competitor_name", "phone_number", "music_url"):
            data.pop(field)

        form = CompetitorForm(data=data)

        self.assertFalse(form.is_valid())
        for field in ("email", "legal_name", "fan_name", "competitor_name", "phone_number", "music_url"):
            with self.subTest(field=field):
                self.assertIn(field, form.errors)
