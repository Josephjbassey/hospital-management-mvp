from django.contrib.auth.models import Group
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import User


@receiver(post_save, sender=User)
def sync_user_role_group(sender, instance: User, **kwargs):
    """Keep Django Group membership aligned with the user's current role."""
    role_names = {choice[0] for choice in User.Role.choices}
    group, _ = Group.objects.get_or_create(name=instance.role)
    # Remove any stale role groups and ensure current role group is attached
    stale_groups = instance.groups.filter(name__in=role_names).exclude(pk=group.pk)
    if stale_groups.exists():
        instance.groups.remove(*stale_groups)
    if not instance.groups.filter(pk=group.pk).exists():
        instance.groups.add(group)
