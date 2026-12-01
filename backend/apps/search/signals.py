from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models.signals import post_delete, pre_save
from django.dispatch import receiver

from apps.projects.infrastructure.django.models import Project
from apps.search.tasks import (
    delete_project_document_task,
    delete_user_document_task,
    index_user_task,
)


@receiver(post_delete, sender=Project)
def remove_deleted_project_from_search(sender, instance, **kwargs):
    project_id = str(instance.pk)
    transaction.on_commit(lambda: delete_project_document_task.delay(project_id))


@receiver(post_delete, sender=get_user_model())
def remove_deleted_user_from_search(sender, instance, **kwargs):
    user_id = str(instance.pk)
    transaction.on_commit(lambda: delete_user_document_task.delay(user_id))


@receiver(pre_save, sender=get_user_model())
def synchronize_user_search_visibility(sender, instance, **kwargs):
    if instance._state.adding:
        return

    previous = sender.objects.filter(pk=instance.pk).values("is_active").first()
    if previous is None or previous["is_active"] == instance.is_active:
        return

    user_id = str(instance.pk)
    if instance.is_active:
        transaction.on_commit(lambda: index_user_task.delay(user_id))
    else:
        transaction.on_commit(lambda: delete_user_document_task.delay(user_id))
