# Performance test data

After configuring the backend and applying migrations, run:

```powershell
uv run python manage.py seed_performance
```

By default, this command creates 50 accounts (`perf_0001` through `perf_0050`), 1,000 goals, 8,000 tasks, and 6,000 likes on public goals. It uses varied data and a fixed random seed so subsequent runs keep the same workload. Generated credentials are stored in `backend/.seed-credentials.txt`, which is ignored by Git. Existing accounts and goals outside the seed prefix are preserved.

You can adjust the workload with `--users`, `--goals-per-user`, `--tasks-per-goal`, `--likes`, and `--prefix`. For example:

```powershell
uv run python manage.py seed_performance --users 100 --goals-per-user 30 --tasks-per-goal 10 --likes 15000 --prefix perf2
```

Likes from seeded accounts on seeded goals are synchronized to the requested count on every run. Use seeded accounts and prefixes for testing only. The command uses the Python standard library; Faker is not required.
