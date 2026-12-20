import datetime

from django.test import SimpleTestCase

from core.models import Event


class EventModuleStartDateTests(SimpleTestCase):
    MODULES = (
        ("panels", "is_panels_open"),
        ("merchants", "is_merchants_open"),
        ("performers", "is_performers_open"),
        ("partyfloor", "is_partyfloor_open"),
        ("competitors", "is_competitors_open"),
        ("volunteers", "is_volunteers_open"),
    )

    def test_module_is_open_on_or_after_its_start_date(self):
        today = datetime.date.today()

        for module, method_name in self.MODULES:
            for start_date in (today - datetime.timedelta(days=1), today):
                with self.subTest(module=module, start_date=start_date):
                    event = Event(**{f"module_{module}_start_date": start_date})
                    self.assertTrue(getattr(event, method_name)())

    def test_module_is_closed_before_its_start_date(self):
        future = datetime.date.today() + datetime.timedelta(days=1)

        for module, method_name in self.MODULES:
            with self.subTest(module=module):
                event = Event(**{f"module_{module}_start_date": future})
                self.assertFalse(getattr(event, method_name)())

    def test_module_is_closed_when_start_date_is_unset(self):
        for module, method_name in self.MODULES:
            with self.subTest(module=module):
                event = Event(**{f"module_{module}_start_date": None})
                self.assertFalse(getattr(event, method_name)())
