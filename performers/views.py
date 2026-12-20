import markdown

from core.models import get_current_event
from django.conf import settings
from django.db import IntegrityError
from django.http import HttpResponseRedirect
from django.shortcuts import render
from django.urls import reverse
from modules.email import send_paw_email_new

from .forms import PerformerForm
from .models import Event, Performer, PerformerContent

# Create your views here.
def index(request):
    event = get_current_event()
    content = PerformerContent.objects.first()
    context = {
        'is_djs': True,
        'event': event,
        'page_content': markdown.markdown(content.page_interstitial)
    }
    return render(request, "performer.html", context)

def apply(request):
    event = get_current_event()
    content = PerformerContent.objects.first()
    form = PerformerForm()

    if not event.is_performers_open():
        return HttpResponseRedirect(reverse('performers:index'))

    context = {
        'is_djs': True,
        'event': event,
        'page_content': markdown.markdown(content.page_apply),
        'form': form
    }
    return render(request, 'performer-apply.html', context)

def new(request):
    event = get_current_event()
    content = PerformerContent.objects.first()
    form = PerformerForm(request.POST)

    if form.is_valid():
        performer = form.save(commit=False)
        performer.event = event
        performer.save()

        send_paw_email_new(content.email_submit, {'performer': performer}, subject='PAWCon DJ Application', recipient_list=[performer.email], reply_to=settings.PERFORMERS_EMAIL)
        return HttpResponseRedirect(reverse('performers:confirm'))
    
    context = {
        'is_djs': True,
        'event': event,
        'page_content': markdown.markdown(content.page_apply),
        'form': form
    }

    return render(request, 'performer-apply.html', context)

def confirm(request):
    event = get_current_event()
    content = PerformerContent.objects.first()

    context = {
        'is_djs': True,
        'event': event,
        'page_content': markdown.markdown(content.page_confirmation),
    }
    return render(request, 'performer-confirm.html', context)
