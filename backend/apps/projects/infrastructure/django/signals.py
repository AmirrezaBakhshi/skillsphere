from functools import partial

from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver

from apps.projects.infrastructure.django.models import Project


@receiver(post_delete, sender=Project)
def delete_project_file_after_commit(sender, instance, **kwargs):
    if not instance.file:
        return

    storage = instance.file.storage
    stored_name = instance.file.name
    if stored_name:
        # Keep the blob if the surrounding database transaction rolls back.
        transaction.on_commit(partial(storage.delete, stored_name), robust=True)
