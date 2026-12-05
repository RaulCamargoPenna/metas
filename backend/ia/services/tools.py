from django.db.models import Count
from langchain_core.tools import tool

from goals.models import Goals
from ia.models import Conversation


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

@tool
def retrieve_chat_history(user_id: int, messages_qnt: int = 10) -> list[dict]:
    "Carrega a quantidade desejada de mensagens e devolve a list ordenada da mais recente para a mais antiga."
    messages = list(
        Conversation.objects.filter(user_id=user_id)
        .order_by('-created_at')[:messages_qnt]
        .values("id", "role", "message", "created_at")
    )
    
    return messages[::-1]

@tool
def retrieve_comments_information(user_id: int) -> list[dict]:
    "Retorna as informações de comentários em uma Meta."
    queryset = (
        Goals.objects
        .filter(user_id=user_id)
        .prefetch_related("comments")
        .annotate(
            total_comments=Count('comments', distinct=True)
        )
    )
    
    return [{
        "goal": item.name,
        "description": item.description,
        "total_comments": item.total_comments,
        "comments": [
            comment.comment for comment in item.comments.all()
        ]
    } for item in queryset]