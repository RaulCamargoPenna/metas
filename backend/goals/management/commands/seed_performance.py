"""Populate the local application database with repeatable performance data."""

import random
import re
import secrets
from pathlib import Path

from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand, CommandError

from accounts.models import CustomUser
from goals.models import Goals, Likes, Tasks


FIRST_NAMES = ("Ana", "Bruno", "Camila", "Daniel", "Elisa", "Felipe", "Gabriela", "Hugo", "Isabela", "João")
LAST_NAMES = ("Almeida", "Barbosa", "Costa", "Dias", "Ferreira", "Gomes", "Lima", "Martins", "Oliveira", "Silva")
TOPICS = (
    "Estudar inglês", "Correr uma meia maratona", "Ler mais livros", "Aprender Python",
    "Organizar as finanças", "Criar um portfólio", "Cozinhar melhor", "Praticar violão",
    "Melhorar o sono", "Fazer exercícios", "Planejar uma viagem", "Estudar para concursos",
)
TASKS = (
    "Definir o plano", "Separar materiais", "Agendar horário", "Concluir a primeira etapa",
    "Revisar o progresso", "Praticar por uma semana", "Registrar resultados", "Ajustar a rotina",
    "Concluir a próxima etapa", "Compartilhar o aprendizado", "Fazer uma revisão", "Planejar a continuidade",
)


class Command(BaseCommand):
    help = "Cria contas, metas, tarefas e curtidas para medir consultas e cache. Pode ser executado novamente sem duplicar dados."

    def add_arguments(self, parser):
        parser.add_argument("--users", type=int, default=50)
        parser.add_argument("--goals-per-user", type=int, default=20)
        parser.add_argument("--tasks-per-goal", type=int, default=8)
        parser.add_argument("--likes", type=int, default=6000)
        parser.add_argument("--prefix", default="perf")

    def handle(self, *args, **options):
        user_count = options["users"]
        goals_per_user = options["goals_per_user"]
        tasks_per_goal = options["tasks_per_goal"]
        like_count = options["likes"]
        prefix = options["prefix"]
        if min(user_count, goals_per_user, tasks_per_goal) < 1 or like_count < 0:
            raise CommandError("Users, goals-per-user e tasks-per-goal devem ser positivos; likes não pode ser negativo.")
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,15}", prefix):
            raise CommandError("Prefix deve começar com letra minúscula e conter somente letras, números ou _ (até 16 caracteres).")

        expected_users = [f"{prefix}_{i:04d}" for i in range(1, user_count + 1)]
        existing_users = CustomUser.objects.in_bulk(expected_users, field_name="username")
        missing_users = [name for name in expected_users if name not in existing_users]
        credentials_path = Path(__file__).resolve().parents[3] / ".seed-credentials.txt"
        if missing_users:
            saved_password = None
            if credentials_path.exists():
                for line in credentials_path.read_text(encoding="utf-8").splitlines():
                    if line.startswith("Senha: "):
                        saved_password = line.removeprefix("Senha: ")
                        break
            password = saved_password or secrets.token_urlsafe(18)
            password_hash = make_password(password)
            CustomUser.objects.bulk_create(
                [CustomUser(
                    username=name,
                    first_name=FIRST_NAMES[i % len(FIRST_NAMES)],
                    last_name=LAST_NAMES[i % len(LAST_NAMES)],
                    email=f"{name}@example.test",
                    bio=f"Conta de teste para consultas e cache ({prefix}).",
                    password=password_hash,
                ) for i, name in enumerate(missing_users)],
                batch_size=400,
            )
            credentials_path.write_text(
                f"Contas de carga: {prefix}_0001 a {expected_users[-1]}\nSenha: {password}\n",
                encoding="utf-8",
            )
        users = CustomUser.objects.in_bulk(expected_users, field_name="username")

        rng = random.Random(20261120)
        goal_specs = []
        for username in expected_users:
            for number in range(1, goals_per_user + 1):
                topic = TOPICS[rng.randrange(len(TOPICS))]
                name = f"Carga {number:04d}: {topic}"
                public = rng.random() < 0.8
                goal_specs.append((username, name, topic, public))

        existing_goals = {
            (goal.user_id, goal.name): goal
            for goal in Goals.objects.filter(user__username__in=expected_users, name__startswith="Carga ")
        }
        new_goals = []
        for username, name, topic, public in goal_specs:
            user = users[username]
            if (user.pk, name) not in existing_goals:
                new_goals.append(Goals(
                    user=user, name=name, public=public,
                    description=f"Plano de teste: {topic.lower()}. Acompanhar etapas, progresso e resultados ao longo do tempo.",
                ))
        Goals.objects.bulk_create(new_goals, batch_size=400)
        goals = {
            (goal.user_id, goal.name): goal
            for goal in Goals.objects.filter(user__username__in=expected_users, name__startswith="Carga ")
        }
        selected_goals = [goals[(users[username].pk, name)] for username, name, _, _ in goal_specs]

        existing_tasks = set(
            Tasks.objects.filter(goal__in=selected_goals).values_list("goal_id", "name")
        )
        new_tasks = []
        for goal in selected_goals:
            for number in range(1, tasks_per_goal + 1):
                name = f"Etapa {number:03d}: {TASKS[(number - 1) % len(TASKS)]}"
                completed = rng.random() < 0.4
                if (goal.pk, name) not in existing_tasks:
                    new_tasks.append(Tasks(
                        goal=goal, name=name,
                        description=f"Atividade {number} para {goal.name.lower()}.",
                        completed=completed,
                    ))
        Tasks.objects.bulk_create(new_tasks, batch_size=400)

        public_goals = [goal for goal in selected_goals if goal.public]
        possible_likes = sum(user.pk != goal.user_id for user in users.values() for goal in public_goals)
        if like_count > possible_likes:
            raise CommandError(f"Likes excede os {possible_likes} pares possíveis entre contas e metas públicas.")
        existing_likes = {
            (like.user_id, like.goal_id): like.pk
            for like in Likes.objects.filter(goal__in=public_goals, user__in=users.values())
        }
        # Favor a small group of popular goals so hot and cold cache keys both exist.
        weights = [12 if i % 10 == 0 else 1 for i in range(len(public_goals))]
        desired_likes = set()
        user_list = list(users.values())
        while len(desired_likes) < like_count:
            user = rng.choice(user_list)
            goal = rng.choices(public_goals, weights=weights, k=1)[0]
            if user.pk != goal.user_id:
                desired_likes.add((user.pk, goal.pk))
        stale_ids = [pk for pair, pk in existing_likes.items() if pair not in desired_likes]
        for start in range(0, len(stale_ids), 400):
            Likes.objects.filter(pk__in=stale_ids[start:start + 400]).delete()
        new_likes = [Likes(user_id=user_id, goal_id=goal_id)
                     for user_id, goal_id in desired_likes - existing_likes.keys()]
        Likes.objects.bulk_create(new_likes, batch_size=400)

        self.stdout.write(self.style.SUCCESS(
            f"Criados: {len(missing_users)} contas, {len(new_goals)} metas, "
            f"{len(new_tasks)} tarefas, {len(new_likes)} curtidas; "
            f"{len(stale_ids)} curtidas antigas da carga removidas. "
            f"Conjunto: {len(users)} contas, {len(selected_goals)} metas, "
            f"{len(selected_goals) * tasks_per_goal} tarefas, {like_count} curtidas planejadas."
        ))
        if missing_users:
            self.stdout.write(f"Credenciais das contas novas: {credentials_path}")
