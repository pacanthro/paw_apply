import datetime
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from core.models import Event
from merchants import views as merchant_views
from merchants.forms import MerchantForm
from merchants.models import Merchant, MerchantContent, MerchantState, Table


class MerchantTests(TestCase):
    def setUp(self):
        today = datetime.date.today()
        self.event = Event.objects.create(
            event_name="Test Event",
            event_start=today,
            event_end=today + datetime.timedelta(days=10),
            submissions_end=today + datetime.timedelta(days=5),
            max_merchants=1,
            module_merchants_enabled=True,
            module_merchants_start_date=today,
        )
        self.table_full = Table.objects.create(key="FULL", name="Full", order=1, deleted=False)
        self.table_double = Table.objects.create(key="DOUB", name="Double", order=2, deleted=False)
        MerchantContent.objects.create(
            card_title="Merchant Host Card",
            card_body="Card body",
            card_cta="Apply now",
            page_interstitial="Interstitial content",
            page_apply="Apply content",
            page_confirmation="Confirmation content",
            email_submit="Submit email content",
            email_accepted="Accepted email content",
            email_payment_requested="Payment requested email content",
            email_payment_confirmed="Payment confirmed email content",
            email_payment_remind="Payment remind email content",
            email_declined="Declined email content",
            email_waitlisted="Waitlisted email content",
            email_assigned="Assigned email content",
        )

    def _valid_form_data(self, **overrides):
        data = {
            "email": "merchant@example.com",
            "legal_name": "Legal Name",
            "fan_name": "Fan Name",
            "phone_number": "123-456-7890",
            "table_size": self.table_full.pk,
            "business_name": "Business Name",
            "wares_description": "Art and prints",
            "underpaw_interest": False,
            "helper_legal_name": "",
            "helper_fan_name": "",
            "special_requests": "",
        }
        data.update(overrides)
        return data

    def _create_merchant(self, **overrides):
        data = {
            "event": self.event,
            "email": "existing@example.com",
            "legal_name": "Existing Legal",
            "fan_name": "Existing Fan",
            "phone_number": "555-555-5555",
            "table_size": self.table_full,
            "business_name": "Existing Biz",
            "wares_description": "Existing wares",
            "underpaw_interest": False,
            "helper_legal_name": "",
            "helper_fan_name": "",
            "special_requests": "",
        }
        data.update(overrides)
        return Merchant.objects.create(**data)

    def test_form_rejects_duplicate_email(self):
        self._create_merchant(email="dup@example.com")
        form = MerchantForm(data=self._valid_form_data(email="dup@example.com"))

        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)

    def test_form_accepts_unique_email(self):
        form = MerchantForm(data=self._valid_form_data(email="unique@example.com"))

        self.assertTrue(form.is_valid())

    def test_apply_redirects_before_module_start_date(self):
        self.event.module_merchants_start_date = datetime.date.today() + datetime.timedelta(days=1)
        self.event.save(update_fields=["module_merchants_start_date"])

        response = self.client.get(reverse("merchants:apply"))

        self.assertRedirects(response, reverse("merchants:index"))

    def test_form_rejects_missing_required_fields(self):
        data = self._valid_form_data()
        data.pop("legal_name")
        data["business_name"] = ""
        form = MerchantForm(data=data)

        self.assertFalse(form.is_valid())
        self.assertIn("legal_name", form.errors)
        self.assertIn("business_name", form.errors)

    def test_form_rejects_malformed_email(self):
        form = MerchantForm(data=self._valid_form_data(email="not-an-email"))

        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)

    def test_form_rejects_unknown_or_deleted_table(self):
        deleted_table = Table.objects.create(key="DEAD", name="Deleted", order=3, deleted=True)

        for table_size in ("MISSING", deleted_table.pk):
            with self.subTest(table_size=table_size):
                form = MerchantForm(data=self._valid_form_data(table_size=table_size))
                self.assertFalse(form.is_valid())
                self.assertIn("table_size", form.errors)

    def test_duplicate_email_is_scoped_to_event(self):
        other_event = Event.objects.create(
            event_name="Other Event",
            event_start=self.event.event_start - datetime.timedelta(days=30),
            event_end=self.event.event_end - datetime.timedelta(days=30),
            submissions_end=self.event.submissions_end - datetime.timedelta(days=30),
            max_merchants=10,
            module_merchants_enabled=True,
            module_merchants_start_date=self.event.module_merchants_start_date,
        )
        self._create_merchant(event=other_event, email="reused@example.com")

        form = MerchantForm(data=self._valid_form_data(email="reused@example.com"))

        self.assertTrue(form.is_valid())

    def test_is_merchants_full_counts_tables_and_excludes_denied_deleted(self):
        self.event.max_merchants = 1
        self.event.save()

        for i in range(10):
            self._create_merchant(email=f"full{i}@example.com", table_size=self.table_full)

        for i in range(6):
            self._create_merchant(email=f"double{i}@example.com", table_size=self.table_double)

        for i in range(3):
            self._create_merchant(
                email=f"denied{i}@example.com",
                table_size=self.table_full,
                merchant_state=MerchantState.STATE_DENIED,
            )

        for i in range(3):
            self._create_merchant(
                email=f"deleted{i}@example.com",
                table_size=self.table_full,
                merchant_state=MerchantState.STATE_DELETED,
            )

        is_merchants_full = merchant_views.__dict__["__is_merchants_full"]
        self.assertTrue(is_merchants_full())

        self.event.max_merchants = 100
        self.event.save()
        self.assertFalse(is_merchants_full())

    def test_denied_deleted_do_not_count_toward_capacity(self):
        self.event.max_merchants = 1
        self.event.save()

        self._create_merchant(
            email="denied@example.com",
            table_size=self.table_full,
            merchant_state=MerchantState.STATE_DENIED,
        )
        self._create_merchant(
            email="deleted@example.com",
            table_size=self.table_double,
            merchant_state=MerchantState.STATE_DELETED,
        )

        is_merchants_full = merchant_views.__dict__["__is_merchants_full"]
        self.assertFalse(is_merchants_full())

    def test_apply_redirects_when_full(self):
        self.event.max_merchants = 0
        self.event.save()

        for i in range(10):
            self._create_merchant(email=f"double{i}@example.com", table_size=self.table_double)

        response = self.client.get(reverse("merchants:apply"))
        self.assertRedirects(response, reverse("merchants:index"))

    @patch("merchants.views.send_paw_email_new")
    def test_new_creates_merchant_and_sends_email(self, mock_send_email):
        response = self.client.post(reverse("merchants:new"), data=self._valid_form_data())

        self.assertRedirects(response, reverse("merchants:confirm"))
        self.assertEqual(Merchant.objects.count(), 1)
        self.assertEqual(Merchant.objects.first().email, "merchant@example.com")

        mock_send_email.assert_called_once()

    @patch("merchants.views.send_paw_email_new")
    def test_new_invalid_form_rerenders_without_creating_or_emailing(self, mock_send_email):
        response = self.client.post(
            reverse("merchants:new"),
            data=self._valid_form_data(email="invalid-email", business_name=""),
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "merch-apply.html")
        self.assertIn("email", response.context["form"].errors)
        self.assertIn("business_name", response.context["form"].errors)
        self.assertEqual(Merchant.objects.count(), 0)
        mock_send_email.assert_not_called()

    @patch("merchants.views.send_paw_email_new")
    def test_new_duplicate_email_does_not_create_or_email(self, mock_send_email):
        self._create_merchant(email="merchant@example.com")

        response = self.client.post(reverse("merchants:new"), data=self._valid_form_data())

        self.assertEqual(response.status_code, 200)
        self.assertIn("email", response.context["form"].errors)
        self.assertEqual(Merchant.objects.count(), 1)
        mock_send_email.assert_not_called()

    @patch("merchants.views.send_paw_email_new", side_effect=RuntimeError("email service unavailable"))
    def test_new_email_failure_propagates_after_application_is_saved(self, mock_send_email):
        with self.assertRaisesMessage(RuntimeError, "email service unavailable"):
            self.client.post(reverse("merchants:new"), data=self._valid_form_data())

        self.assertEqual(Merchant.objects.count(), 1)
        mock_send_email.assert_called_once()

    def test_index_renders_template_and_context(self):
        response = self.client.get(reverse("merchants:index"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "merchants.html")
        self.assertEqual(response.context["event"], self.event)

    def test_index_shows_module_start_date_before_opening(self):
        start_date = datetime.date.today() + datetime.timedelta(days=4)
        self.event.module_merchants_start_date = start_date
        self.event.save(update_fields=["module_merchants_start_date"])

        response = self.client.get(reverse("merchants:index"))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, reverse("merchants:apply"))
        self.assertContains(response, start_date.strftime("%b %d, %Y"))

    def test_index_hides_apply_button_when_submissions_closed(self):
        self.event.submissions_end = datetime.date.today() - datetime.timedelta(days=1)
        self.event.module_merchants_start_date = datetime.date.today() + datetime.timedelta(days=1)
        self.event.save(update_fields=["submissions_end", "module_merchants_start_date"])

        response = self.client.get(reverse("merchants:index"))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, reverse("merchants:apply"))

    def test_index_hides_module_when_disabled(self):
        self.event.module_merchants_enabled = False
        self.event.save(update_fields=["module_merchants_enabled"])

        response = self.client.get(reverse("merchants:index"))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, reverse("merchants:apply"))
        self.assertEqual(response.context["merchant_count"], 0)
        self.assertEqual(response.context["max_merchants"], self.event.max_merchants)

    def test_apply_renders_template_when_open(self):
        response = self.client.get(reverse("merchants:apply"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "merch-apply.html")
        self.assertEqual(response.context["event"], self.event)
        self.assertIn("form", response.context)

    def test_apply_hides_form_when_module_disabled(self):
        self.event.module_merchants_enabled = False
        self.event.save(update_fields=["module_merchants_enabled"])

        response = self.client.get(reverse("merchants:apply"))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "<form", html=False)

    def test_confirm_renders_template(self):
        response = self.client.get(reverse("merchants:confirm"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "merch-confirm.html")

    def test_index_with_past_event(self):
        self.event.event_end = datetime.date.today() - datetime.timedelta(days=1)
        self.event.save()

        response = self.client.get(reverse("merchants:index"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["event"], self.event)
        self.assertEqual(response.context["merchant_count"], Merchant.objects.filter(event=self.event).count())
        self.assertEqual(response.context["max_merchants"], self.event.max_merchants)
