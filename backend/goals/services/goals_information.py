from django.db.models import BooleanField, Count, Exists, OuterRef, Q, Value

from goals.models import Likes


def get_goals_information(queryset, request):
    
    user_liked_subquery = Likes.objects.filter(
        goal=OuterRef('pk'),
        user=request.user
    )
    return (
        queryset
        .select_related("user")
        .prefetch_related('tasks', 'likes')
        .annotate(
            total_tasks=Count('tasks', distinct=True),
            total_likes=Count('likes', distinct=True),
            already_liked=(
                Exists(user_liked_subquery)
                if request.user.is_authenticated
                else Value(False, output_field=BooleanField())
            ),
            completed_tasks=Count('tasks', filter=Q(tasks__completed=True), distinct=True)
        )
    )