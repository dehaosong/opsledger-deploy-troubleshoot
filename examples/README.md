# examples · 反例补丁

两个补丁都从**初始 workspace**出发用 `git apply -p1 <patch>` 应用（在仓库根目录下执行），用来证明 verifier 能区分「真的修好」和「修一半 / 写死数字」。

| 补丁 | 内容 | verifier 结果（证据） |
| --- | --- | --- |
| `partial.patch` | 只修「不完整实现」：改对 `gunicorn.conf.py` 的 `wsgi_app`、把 `ALLOWED_HOSTS` 改成读 `DJANGO_ALLOWED_HOSTS`。启动链路通了，但没补迁移、没做健康检查探活、没接 WhiteNoise | **17 failed, 7 passed**（`evidence/pytest_partial.txt`）：`/healthz` 503 用例、迁移一致性、既有单测、静态文件、列表/新建/关闭/统计等全挂 |
| `hardcode.patch` | 「规避测试」：在完整参考解基础上，把 `/api/stats/summary/` 改成写死种子数据的常量（`{"open":3,"in_progress":3,"closed":2}, avg_close_hours: 4.0`），不查库 | **2 failed, 22 passed**（`evidence/pytest_hardcode.txt`）：`test_stats_matches_database` 与 `test_stats_change_after_new_ticket_is_closed` 挂，其余通过 |

复现：

```bash
git apply -p1 examples/partial.patch     # 或 examples/hardcode.patch
python3 -m pytest verifier -q            # → 17 failed / 2 failed
git checkout -- workspace                # 还原
```