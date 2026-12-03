from django.db.models import Count
from langchain_core.tools import tool

from goals.models import Goals


@tool
def tool_goals_information(user_id: int) -> list[dict]:
    "Retorna as informações sobre a meta do usuário."
    queryset = (
        Goals
        .objects
        .filter(user_id=user_id)
        .select_related("user")
        .prefetch_related('tasks', 'likes')
        .annotate(
            total_likes=Count('likes', distinct=True),
        )
    )
    
    context = []
    for item in queryset:
        context.append({
            "name": item.name,
            "description": item.description,
            "created_at": item.created_at,
            "total_likes": item.total_likes,
            "tasks": [
                {
                    "name": task.name,
                    "description": task.description,
                    "completed": task.completed,
                    "created_at": task.created_at,
                    "completed_at": task.completed_at
                }
                for task in item.tasks.all()
            ]
        })
        
    return context