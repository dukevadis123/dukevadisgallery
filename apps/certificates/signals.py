from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.orders.models import Order
from .services import CertificateService


@receiver(post_save, sender=Order)
def auto_generate_certificate(sender, instance, created, **kwargs):
    if not created and instance.status == "confirmed":
        was_confirmed = True
        if instance.tracker.has_changed("status"):
            was_confirmed = instance.tracker.previous("status") != "confirmed"
        if was_confirmed:
            CertificateService.generate_for_order(instance)
