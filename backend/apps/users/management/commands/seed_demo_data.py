import os
from datetime import timedelta

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db.models import Count
from django.utils import timezone

from apps.activity.infrastructure.django.models import ActivityLog
from apps.chat.infrastructure.django.models import Conversation, Message
from apps.notifications.infrastructure.django.models import Notification
from apps.projects.infrastructure.django.models import Project, Tag
from apps.users.infrastructure.django.models import User


PDF_CONTENT = (
    b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n"
    b"trailer\n<< /Root 1 0 R >>\n%%EOF\n"
)


class Command(BaseCommand):
    help = "Create deterministic local-only SkillSphere demo users and content."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Demo data can only be seeded when DEBUG=True.")

        password = os.environ.get("SKILLSPHERE_DEMO_PASSWORD")
        if not password or len(password) < 12:
            raise CommandError(
                "Set SKILLSPHERE_DEMO_PASSWORD to a password of at least 12 characters."
            )

        demo_user, created = User.objects.get_or_create(
            email="demo@skillsphere.local",
            defaults={
                "username": "demo-builder",
                "first_name": "Demo",
                "last_name": "Builder",
                "bio": "Full-stack developer exploring backend systems and practical AI.",
            },
        )
        # Make repeated local seeding deterministic: the documented demo
        # credential must remain usable even when the user already exists.
        demo_user.set_password(password)
        demo_user.save(update_fields=["password"])

        collaborators = []
        for email, username, first_name, bio in [
            (
                "alex@skillsphere.local",
                "alex-designs",
                "Alex",
                "Product designer building thoughtful learning experiences.",
            ),
            (
                "jordan@skillsphere.local",
                "jordan-builds",
                "Jordan",
                "Python developer interested in search and developer tooling.",
            ),
        ]:
            user, was_created = User.objects.get_or_create(
                email=email,
                defaults={
                    "username": username,
                    "first_name": first_name,
                    "bio": bio,
                },
            )
            if was_created:
                user.set_unusable_password()
                user.save(update_fields=["password"])
            collaborators.append(user)

        project_specs = [
            (
                demo_user,
                "API Starter Kit",
                "A modular Django REST API starter with authentication, permissions, and tests.",
                ["python", "django", "api"],
                12,
            ),
            (
                collaborators[0],
                "Habit Tracker Interface",
                "A responsive habit tracking experience with accessible components and clear progress states.",
                ["react", "typescript", "ui"],
                31,
            ),
            (
                collaborators[1],
                "Knowledge Search Assistant",
                "A Python search prototype exploring retrieval, ranking, and useful knowledge discovery.",
                ["python", "ai", "search"],
                24,
            ),
            (
                collaborators[1],
                "Developer Observability Toolkit",
                "A small toolkit for structured logs, service health checks, and operational visibility.",
                ["python", "backend", "tools"],
                17,
            ),
        ]

        projects = []
        for owner, title, description, tag_names, downloads in project_specs:
            project, was_created = Project.objects.get_or_create(
                owner=owner,
                title=title,
                defaults={
                    "description": description,
                    "file_size": len(PDF_CONTENT),
                    "content_type": "application/pdf",
                    "status": "ready",
                    "download_count": downloads,
                },
            )
            project.description = description
            project.status = "ready"
            project.download_count = downloads
            if not project.file:
                project.file.save(
                    f"{title.lower().replace(' ', '-')}.pdf",
                    ContentFile(PDF_CONTENT),
                    save=False,
                )
            project.save()
            tags = [Tag.objects.get_or_create(name=name)[0] for name in tag_names]
            project.tags.set(tags)
            projects.append(project)

        Notification.objects.get_or_create(
            user=demo_user,
            verb="welcome",
            message="Welcome to SkillSphere — start by sharing something you have built.",
            defaults={"level": "success"},
        )
        Notification.objects.get_or_create(
            user=demo_user,
            verb="recommendation",
            message="New projects matching your interests are ready to explore.",
            defaults={"level": "info"},
        )
        Notification.objects.get_or_create(
            user=demo_user,
            verb="collaboration",
            message="Alex invited you to exchange feedback on a project.",
            defaults={"level": "info"},
        )

        alex = collaborators[0]
        conversation = next(
            (
                item
                for item in Conversation.objects.filter(participants=demo_user).prefetch_related("participants")
                if {participant.pk for participant in item.participants.all()}
                == {demo_user.pk, alex.pk}
            ),
            None,
        )
        if conversation is None:
            conversation = Conversation.objects.create()
            conversation.participants.add(demo_user, alex)

        messages = [
            (alex, "I had a look at your API starter — the modular structure is clear."),
            (demo_user, "Thanks! I am focusing on keeping the application boundaries explicit."),
            (alex, "That makes sense. I can share a few ideas for the project discovery flow."),
        ]
        for sender, body in messages:
            Message.objects.get_or_create(
                conversation=conversation, sender=sender, body=body
            )

        ActivityLog.objects.filter(user=demo_user, action__startswith="demo:").delete()
        now = timezone.now()
        for day in range(13, -1, -1):
            entry = ActivityLog.objects.create(
                user=demo_user,
                action="demo:project_activity",
                path="/api/v1/projects/",
                method="GET",
                status_code=200,
            )
            ActivityLog.objects.filter(pk=entry.pk).update(
                created_at=now - timedelta(days=day, hours=2)
            )

        self.stdout.write(
            self.style.SUCCESS(
                "Demo data is ready. Sign in as demo@skillsphere.local "
                "with the SKILLSPHERE_DEMO_PASSWORD value you supplied."
            )
        )
